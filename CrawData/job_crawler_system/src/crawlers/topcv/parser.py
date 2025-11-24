"""
TopCV Parser Module

Module chứa các hàm parse và clean dữ liệu từ HTML của TopCV.
Updated selectors for TopCV structure (Nov 2025).
"""

import re
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def clean_text(text: Optional[str]) -> str:
    """Clean text: remove extra whitespace, newlines."""
    if not text:
        return ""
    # Remove html tags remnants if any (basic) and normalize whitespace
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_salary(salary_text: str) -> Dict[str, Any]:
    """Parse salary text và extract min, max, currency."""
    result = {
        'raw': clean_text(salary_text),
        'min': None,
        'max': None,
        'currency': 'VND'
    }
    
    if not salary_text:
        return result
    
    salary_text_lower = salary_text.lower()
    
    # Check negotiable
    if any(k in salary_text_lower for k in ['thỏa thuận', 'thương lượng', 'negotiable', 'cạnh tranh']):
        return result
    
    # Detect currency
    multiplier = 1
    if '$' in salary_text or 'usd' in salary_text_lower:
        result['currency'] = 'USD'
    else:
        result['currency'] = 'VND'
        if 'triệu' in salary_text_lower:
            multiplier = 1000000
        elif 'trăm' in salary_text_lower and 'nghìn' in salary_text_lower:
            multiplier = 100000
    
    # Extract numbers
    numbers = re.findall(r'(\d+(?:\.\d+)?)', salary_text)
    
    if len(numbers) >= 2:
        result['min'] = float(numbers[0]) * multiplier
        result['max'] = float(numbers[1]) * multiplier
    elif len(numbers) == 1:
        val = float(numbers[0]) * multiplier
        if any(k in salary_text_lower for k in ['tới', 'đến', 'up to', 'dưới']):
            result['max'] = val
        else:
            result['min'] = val # Default to min like "Từ 10 triệu"
            
    return result


def parse_date(date_text: str) -> Optional[datetime]:
    """Parse date text usually found in lists or details."""
    if not date_text:
        return None
    
    date_text = clean_text(date_text.lower())
    now = datetime.now()
    
    # Relative dates
    if 'hôm nay' in date_text:
        return now
    if 'hôm qua' in date_text:
        return now - timedelta(days=1)
    
    # "Cập nhật 1 giờ trước", "2 ngày trước"
    match = re.search(r'(\d+)\s*(giờ|ngày|phút)', date_text)
    if match:
        val, unit = int(match.group(1)), match.group(2)
        if unit == 'ngày':
            return now - timedelta(days=val)
        elif unit == 'giờ':
            return now - timedelta(hours=val)
        elif unit == 'phút':
            return now - timedelta(minutes=val)

    # Absolute dates DD/MM/YYYY
    match = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', date_text)
    if match:
        try:
            return datetime(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        except ValueError:
            pass
            
    return None


def extract_skills(text: str) -> List[str]:
    """Simple keyword matching for skills."""
    if not text:
        return []
        
    common_skills = [
        'python', 'java', 'javascript', 'typescript', 'c#', '.net', 'php', 'golang', 'ruby',
        'react', 'angular', 'vue', 'nodejs', 'django', 'flask', 'spring', 'laravel',
        'sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'aws', 'azure', 'docker', 'kubernetes',
        'git', 'linux', 'ci/cd', 'machine learning', 'ai', 'data analysis', 'excel'
    ]
    
    found = set()
    text_lower = text.lower()
    for skill in common_skills:
        # Use word boundary to avoid partial matches (e.g. "java" in "javascript")
        if re.search(r'\b' + re.escape(skill) + r'\b', text_lower):
            found.add(skill)
            
    return list(found)


def parse_job_list_item(selector: Any) -> Dict[str, Any]:
    """
    Parse item từ trang danh sách (Search Page).
    Selector input là div class="job-item-search-result"
    """
    job = {}
    try:
        # 1. URL & Title (TopCV Structure: h3.title > a)
        # Đây là phần quan trọng nhất để crawler chạy tiếp
        link_tag = selector.css('h3.title a')
        job['url'] = link_tag.css('::attr(href)').get()
        
        # Title có thể nằm trong span hoặc trực tiếp trong a
        title_raw = link_tag.css('span::text').get() or link_tag.css('::text').get()
        job['title'] = clean_text(title_raw)

        # 2. Company
        job['company'] = clean_text(selector.css('a.company::text').get())
        
        # 3. Logo (Optional)
        job['company_logo'] = selector.css('a.logo img::attr(src)').get()

        # 4. Salary (.title-salary)
        job['salary_raw'] = clean_text(selector.css('.title-salary::text').get())

        # 5. Location (.address)
        job['location'] = clean_text(selector.css('.address::text').get())

        # 6. Posted Date (.time or .up-date)
        date_raw = selector.css('.time::text').get() or selector.css('.up-date::text').get()
        job['posted_date'] = parse_date(date_raw)
        
        # 7. Flags
        job['is_hot'] = bool(selector.css('.avatar-hot').get())

        return job
    except Exception as e:
        logger.error(f"Error parsing list item: {e}")
        return {}


def parse_job_detail(response: Any) -> Dict[str, Any]:
    """
    Parse chi tiết từ trang Job Detail.
    """
    job = {}
    try:
        # --- Header Section (#header-job-info) ---
        header = response.css('#header-job-info')
        
        job['title'] = clean_text(header.css('h1.job-detail-title::text').get())
        job['company'] = clean_text(header.css('.company-title::text').get())
        job['url'] = response.url
        job['http_status'] = response.status

        # --- General Info Box (.box-info-job) ---
        box = response.css('.box-info-job')
        
        # Helper to extract value from box info by icon/label class if possible, 
        # but TopCV usually has specific classes for these values
        
        # Salary
        salary_txt = box.css('.job-detail-info-salary .job-detail-info-value::text').get()
        salary_data = extract_salary(salary_txt)
        job['salary_raw'] = salary_data['raw']
        job['salary_min'] = salary_data['min']
        job['salary_max'] = salary_data['max']
        job['salary_currency'] = salary_data['currency']
        
        # Location
        job['location'] = clean_text(box.css('.job-detail-info-address .job-detail-info-value::text').get())
        
        # Experience
        job['experience'] = clean_text(box.css('.job-detail-info-experience .job-detail-info-value::text').get())
        
        # Deadline
        deadline_txt = response.css('.job-detail-info-deadline::text').get()
        job['deadline'] = parse_date(deadline_txt)

        # --- Content Sections (Description, Requirements) ---
        # TopCV structure: <div class="job-data"> ... <h3>Title</h3> <div>Content</div> ... </div>
        # Using XPath is safest here
        container = response.css('.job-data')
        
        def get_section_text(keyword):
            # Find h3 containing keyword, get following div
            xpath = f".//h3[contains(text(), '{keyword}')]/following-sibling::div[1]"
            lines = container.xpath(xpath).css('::text').getall()
            return clean_text("\n".join(lines))

        job['description'] = get_section_text('Mô tả công việc')
        job['requirements'] = get_section_text('Yêu cầu ứng viên')
        job['benefits'] = get_section_text('Quyền lợi')
        
        # Fallback: if XPath fails, try broad CSS (less accurate)
        if not job['description']:
            # Try getting all text inside job-data excluding h3 headers
            logger.warning(f"XPath extraction failed for {response.url}, using fallback.")
            job['description'] = clean_text(" ".join(container.css('::text').getall()))

        # Extract Skills
        full_text = f"{job['description']} {job['requirements']}"
        job['skills'] = extract_skills(full_text)
        
        # Metadata
        job['source'] = 'topcv'
        job['crawl_timestamp'] = datetime.utcnow()
        job['raw_html'] = response.text[:50000] # Save partial HTML for debug

        return job

    except Exception as e:
        logger.error(f"Error parsing detail page {response.url}: {e}")
        return job


def validate_job_item(job: Dict[str, Any]) -> bool:
    """Validate extracted job data."""
    if not job.get('title'):
        return False
    if not job.get('url'):
        return False
    return True

if __name__ == "__main__":
    # Quick Test
    print("Testing parser with dummy data...")
    print(f"Salary Test: {extract_salary('Tới 20 triệu')}")
    print(f"Date Test: {parse_date('Cập nhật 2 giờ trước')}")