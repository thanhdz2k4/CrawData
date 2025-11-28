"""Test Spider cho TopCV - python test_spider.py"""

import scrapy
from scrapy.crawler import CrawlerProcess
from datetime import datetime


class TestSpider(scrapy.Spider):
    name = 'test'
    start_urls = ['https://www.topcv.vn/tim-viec-lam-moi-nhat']
    
    def parse(self, response):
        jobs = response.css('.job-item-search-result')[:6]
        print(f"✅ Tìm thấy {len(jobs)} jobs")
        
        for job in jobs:
            title = job.css('h3.title span::text').get()
            company = job.css('.company-name::text').get()
            link = job.css('a[aria-label]::attr(href)').get()
            salary = job.css('.title-salary::text').get()
            location = job.css('span.city-text::text').get()
            experience = job.css('label.exp span::text').get()
            
            print(f"📋 {title}")
            print(f"   🏢 {company}")
            print(f"   🔗 {link}")
            print(f"   💰 {salary}")
            print(f"   📍 {location}")
            print(f"   🎯 {experience}")
            
            if link:
                yield response.follow(link, self.parse_detail, meta={
                    'title': title, 'company': company, 'salary': salary, 'url': link
                })
    
    def parse_detail(self, response):
        description = response.css('.job-description__item--content *::text').getall()
        description = ' '.join([t.strip() for t in description if t.strip()])
        yield {
            'title': response.meta.get('title'),
            'company': response.meta.get('company'),
            'salary': response.meta.get('salary'),
            'url': response.meta.get('url'),
            'description': description,
            'crawled_at': datetime.now().isoformat()
        }


if __name__ == "__main__":
    process = CrawlerProcess({
        'FEEDS': {'output.json': {'format': 'json'}},
        'LOG_LEVEL': 'INFO',
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    process.crawl(TestSpider)
    process.start()
