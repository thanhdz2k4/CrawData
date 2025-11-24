"""
TopCV Spider

Scrapy spider để thu thập dữ liệu việc làm từ TopCV.vn.
Hỗ trợ pagination và incremental crawling.

Usage:
    # Run spider
    scrapy crawl topcv_spider
    
    # With custom settings
    scrapy crawl topcv_spider -s DOWNLOAD_DELAY=3
"""

import scrapy
from datetime import datetime, timedelta
import logging
from typing import Generator, Optional
from urllib.parse import urljoin, urlparse, parse_qs

from .items import JobItem, JobListItem
from .parser import (
    parse_job_detail,
    parse_job_list_item,
    validate_job_item,
    clean_text
)

logger = logging.getLogger(__name__)


class TopCVSpider(scrapy.Spider):
    """
    Spider thu thập dữ liệu từ TopCV.vn.
    
    Chiến lược:
    1. Crawl trang danh sách việc làm (pagination)
    2. Extract URLs của các job postings
    3. Crawl chi tiết từng job posting
    4. Incremental crawling: dừng khi gặp job đã crawl trong 24h gần nhất
    
    Custom Settings:
        - DOWNLOAD_DELAY: 2-3 seconds (respect robots.txt)
        - CONCURRENT_REQUESTS: 8-16
        - USER_AGENT: Rotate between multiple user agents
    """
    
    name = 'topcv_spider'
    allowed_domains = ['topcv.vn']
    
    # Load từ config (có thể override)
    custom_settings = {
        'DOWNLOAD_DELAY': 2,
        'CONCURRENT_REQUESTS': 8,
        'ROBOTSTXT_OBEY': True,
        'COOKIES_ENABLED': True,
        'ITEM_PIPELINES': {
            'src.crawlers.common.pipelines.ValidationPipeline': 100,
            'src.crawlers.common.pipelines.MongoPipeline': 300,
        }
    }
    
    def __init__(
        self, 
        max_pages: int = 10,
        incremental: bool = True,
        *args, 
        **kwargs
    ):
        """
        Initialize spider.
        
        Args:
            max_pages: Số trang tối đa cần crawl (default: 10)
            incremental: Bật incremental crawling (default: True)
        """
        super().__init__(*args, **kwargs)
        
        self.max_pages = int(max_pages)
        self.incremental = incremental
        self.stop_crawling = False
        
        # Statistics
        self.stats = {
            'pages_crawled': 0,
            'jobs_found': 0,
            'jobs_detailed': 0,
            'jobs_skipped': 0
        }
        
        # Base URLs
        self.start_urls = [
            'https://www.topcv.vn/tim-viec-lam-moi-nhat',
        ]
        
        logger.info(
            f"TopCVSpider initialized: "
            f"max_pages={self.max_pages}, incremental={self.incremental}"
        )
    
    def start_requests(self):
        """Generate initial requests."""
        for url in self.start_urls:
            yield scrapy.Request(
                url=url,
                callback=self.parse_job_list,
                meta={'page': 1},
                errback=self.errback_httpbin,
                dont_filter=True
            )
    
    def parse_job_list(self, response):
        """
        Parse trang danh sách việc làm.
        
        Extract:
        - Danh sách job URLs
        - Pagination links
        
        Args:
            response: Scrapy response object
        """
        current_page = response.meta.get('page', 1)
        self.stats['pages_crawled'] += 1
        
        logger.info(f"Parsing job list page {current_page}: {response.url}")
        
        # Check if response is text (handle brotli encoding issues)
        try:
            # Try to access response.text to ensure it's decodable
            test_text = response.text
            if not test_text:
                logger.error(f"Empty response body for {response.url}")
                return
        except (AttributeError, Exception) as e:
            logger.warning(f"Cannot decode response body: {e}")
            # Try to decode manually if possible
            try:
                import brotli
                from scrapy.http import HtmlResponse
                
                # Check content encoding header
                content_encoding = response.headers.get('Content-Encoding', b'').decode('utf-8').lower()
                logger.info(f"Content-Encoding: {content_encoding}")
                
                if 'br' in content_encoding or content_encoding == '':
                    # Try to decompress brotli
                    try:
                        body = brotli.decompress(response.body)
                        # Create a new response with decoded body
                        response = HtmlResponse(
                            url=response.url,
                            body=body,
                            encoding='utf-8',
                            request=response.request
                        )
                        logger.info("Successfully decoded brotli response")
                    except Exception as br_error:
                        logger.error(f"Brotli decompression failed: {br_error}")
                        # Maybe it's already decompressed, try to use as-is
                        response = HtmlResponse(
                            url=response.url,
                            body=response.body,
                            encoding='utf-8',
                            request=response.request
                        )
                else:
                    logger.error(f"Unsupported encoding: {content_encoding}")
                    return
                    
            except ImportError:
                logger.error("brotli module not available, install with: pip install brotli")
                return
            except Exception as decode_error:
                logger.error(f"Failed to manually decode response: {decode_error}")
                return
        
        # Extract job items từ trang list
        # CSS selectors có thể cần điều chỉnh dựa trên HTML thực tế của TopCV
        job_selectors = response.css('.job-item, .job-list-item, .job-item-search-result')
        
        if not job_selectors:
            logger.warning(f"No jobs found on page {current_page}")
            return
        
        jobs_on_page = 0
        
        for job_selector in job_selectors:
            if self.stop_crawling:
                logger.info("Stopping crawl due to incremental logic")
                return
            
            # Parse basic info
            job_data = parse_job_list_item(job_selector)
            
            if not job_data.get('url'):
                logger.warning("Job item missing URL, skipping")
                continue
            
            # Make absolute URL
            job_url = urljoin(response.url, job_data['url'])
            
            jobs_on_page += 1
            self.stats['jobs_found'] += 1
            
            # Check for incremental crawling
            if self.incremental and job_data.get('posted_date'):
                # Nếu job cũ hơn 24h, có thể skip
                if isinstance(job_data['posted_date'], datetime):
                    age = datetime.now() - job_data['posted_date']
                    if age > timedelta(hours=24):
                        logger.info(
                            f"Job older than 24h, considering stop: {job_url}"
                        )
                        # Có thể set flag để dừng sau khi xử lý page này
                        # self.stop_crawling = True
            
            # Request job detail page
            yield scrapy.Request(
                url=job_url,
                callback=self.parse_job_detail,
                meta={'list_data': job_data},
                errback=self.errback_httpbin,
                priority=10  # Higher priority for detail pages
            )
        
        logger.info(f"Found {jobs_on_page} jobs on page {current_page}")
        
        # Pagination: lấy trang tiếp theo
        if current_page < self.max_pages and not self.stop_crawling:
            next_page = self._get_next_page_url(response, current_page)
            
            if next_page:
                logger.info(f"Following to page {current_page + 1}")
                yield scrapy.Request(
                    url=next_page,
                    callback=self.parse_job_list,
                    meta={'page': current_page + 1},
                    errback=self.errback_httpbin
                )
            else:
                logger.info("No more pages found")
    
    def parse_job_detail(self, response):
        """
        Parse chi tiết job posting.
        
        Args:
            response: Scrapy response object
        """
        self.stats['jobs_detailed'] += 1
        
        logger.info(f"Parsing job detail: {response.url}")
        
        # Get data from list page
        list_data = response.meta.get('list_data', {})
        
        # Parse full detail
        job_data = parse_job_detail(response)
        
        # Merge với data từ list page (nếu detail page thiếu thông tin)
        for key, value in list_data.items():
            if key not in job_data or not job_data[key]:
                job_data[key] = value
        
        # Validate
        if not validate_job_item(job_data):
            logger.warning(f"Invalid job item, skipping: {response.url}")
            self.stats['jobs_skipped'] += 1
            return
        
        # Convert to Item
        item = JobItem()
        
        # Populate item
        for key, value in job_data.items():
            if key in item.fields:
                item[key] = value
        
        # Ensure required fields
        item['source'] = 'topcv'
        item['crawl_timestamp'] = datetime.utcnow()
        item['url'] = response.url
        item['http_status'] = response.status
        
        # Create raw_data dict (để lưu vào MongoDB)
        item['raw_data'] = {
            'title': item.get('title'),
            'company': item.get('company'),
            'salary_raw': item.get('salary_raw'),
            'description': item.get('description'),
            'requirements': item.get('requirements'),
            'location': item.get('location'),
            'html_body': job_data.get('raw_html', '')[:50000]  # Limit size
        }
        
        logger.info(
            f"Successfully created item: {item.get('title')} at {item.get('company')}"
        )
        
        yield item
    
    def _get_next_page_url(self, response, current_page: int) -> Optional[str]:
        """
        Extract next page URL từ pagination.
        
        TopCV thường dùng format: ?page=2, ?page=3, ...
        
        Args:
            response: Current response
            current_page: Current page number
            
        Returns:
            Next page URL hoặc None
        """
        # Method 1: Tìm link "Next" hoặc "Trang tiếp"
        next_link = response.css(
            'a.next::attr(href), '
            'a.pagination-next::attr(href), '
            'li.next a::attr(href)'
        ).get()
        
        if next_link:
            return urljoin(response.url, next_link)
        
        # Method 2: Construct URL với page parameter
        next_page_num = current_page + 1
        
        # Parse current URL
        parsed = urlparse(response.url)
        
        # Check if URL has page parameter
        if 'page=' in response.url:
            # Replace page number
            next_url = response.url.replace(
                f'page={current_page}',
                f'page={next_page_num}'
            )
        else:
            # Add page parameter
            separator = '&' if '?' in response.url else '?'
            next_url = f"{response.url}{separator}page={next_page_num}"
        
        return next_url
    
    def errback_httpbin(self, failure):
        """Handle request failures."""
        logger.error(f"Request failed: {failure.request.url}")
        logger.error(f"Error: {failure.value}")
    
    def closed(self, reason):
        """Called when spider closes."""
        logger.info(f"Spider closed: {reason}")
        logger.info(f"Statistics: {self.stats}")
        
        # Log summary
        logger.info(
            f"Summary: "
            f"Pages={self.stats['pages_crawled']}, "
            f"Jobs Found={self.stats['jobs_found']}, "
            f"Jobs Detailed={self.stats['jobs_detailed']}, "
            f"Jobs Skipped={self.stats['jobs_skipped']}"
        )


class TopCVFullSpider(TopCVSpider):
    """
    Spider variant để crawl toàn bộ danh sách (không incremental).
    
    Usage:
        scrapy crawl topcv_full_spider -a max_pages=50
    """
    
    name = 'topcv_full_spider'
    
    def __init__(self, *args, **kwargs):
        kwargs['incremental'] = False
        kwargs['max_pages'] = kwargs.get('max_pages', 100)
        super().__init__(*args, **kwargs)


if __name__ == "__main__":
    # Test spider locally
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings
    
    process = CrawlerProcess(get_project_settings())
    process.crawl(TopCVSpider, max_pages=2)
    process.start()
