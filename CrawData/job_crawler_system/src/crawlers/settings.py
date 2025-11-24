# Scrapy settings for job_crawler_system project
#
# For simplicity, this file contains only settings considered important or
# commonly used. You can find more settings consulting the documentation:
#
#     https://docs.scrapy.org/en/latest/topics/settings.html
#     https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
#     https://docs.scrapy.org/en/latest/topics/spider-middleware.html

import sys
import os
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

BOT_NAME = "job_crawler_system"

SPIDER_MODULES = ["src.crawlers.topcv", "src.crawlers.common"]
NEWSPIDER_MODULE = "src.crawlers.topcv"

# Load configuration from config module
try:
    from config import get_setting, get_section
    
    # MongoDB settings
    MONGO_URI = get_setting('mongodb.uri', 'mongodb://localhost:27017')
    MONGO_DATABASE = get_setting('mongodb.database', 'job_crawler_db')
    
    # Scrapy settings from config
    scrapy_config = get_section('scrapy') or {}
    
    CONCURRENT_REQUESTS = scrapy_config.get('concurrent_requests', 16)
    DOWNLOAD_DELAY = scrapy_config.get('download_delay', 2)
    DOWNLOAD_TIMEOUT = scrapy_config.get('download_timeout', 30)
    
    # User agents from config
    USER_AGENTS = get_setting('scrapy.user_agents', [])
    
    # Retry settings
    RETRY_ENABLED = get_setting('scrapy.retry_enabled', True)
    RETRY_TIMES = get_setting('scrapy.retry_times', 3)
    RETRY_HTTP_CODES = get_setting('scrapy.retry_http_codes', [500, 502, 503, 504, 408, 429])
    
    # Proxy settings
    PROXY_ENABLED = get_setting('proxy.enabled', False)
    PROXY_SERVERS = get_setting('proxy.servers', [])

except ImportError:
    # Fallback to default values if config module not available
    MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017')
    MONGO_DATABASE = os.environ.get('MONGO_DATABASE', 'job_crawler_db')
    CONCURRENT_REQUESTS = 16
    DOWNLOAD_DELAY = 2
    DOWNLOAD_TIMEOUT = 30
    USER_AGENTS = []
    RETRY_ENABLED = True
    RETRY_TIMES = 3
    RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429]
    PROXY_ENABLED = False
    PROXY_SERVERS = []


# Crawl responsibly by identifying yourself (and your website) on the user-agent
# USER_AGENT = 'job_crawler_system (+http://www.yourdomain.com)'
# User-Agent will be set by UserAgentRotationMiddleware

# Obey robots.txt rules
ROBOTSTXT_OBEY = True

# Configure maximum concurrent requests performed by Scrapy (default: 16)
CONCURRENT_REQUESTS = CONCURRENT_REQUESTS

# Configure a delay for requests for the same website (default: 0)
# See https://docs.scrapy.org/en/latest/topics/settings.html#download-delay
# See also autothrottle settings and docs
DOWNLOAD_DELAY = DOWNLOAD_DELAY

# The download delay setting will honor only one of:
CONCURRENT_REQUESTS_PER_DOMAIN = 8
# CONCURRENT_REQUESTS_PER_IP = 16

# Disable cookies (enabled by default)
COOKIES_ENABLED = True

# Disable Telnet Console (enabled by default)
# TELNETCONSOLE_ENABLED = False

# Override the default request headers:
DEFAULT_REQUEST_HEADERS = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en,vi',
}

# Enable or disable spider middlewares
# See https://docs.scrapy.org/en/latest/topics/spider-middleware.html
# SPIDER_MIDDLEWARES = {
#    'src.crawlers.common.middlewares.MySpiderMiddleware': 543,
# }

# Enable or disable downloader middlewares
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
DOWNLOADER_MIDDLEWARES = {
    # Disable default UserAgentMiddleware
    'scrapy.downloadermiddlewares.useragent.UserAgentMiddleware': None,
    
    # Enable custom middlewares
    'src.crawlers.common.middlewares.UserAgentRotationMiddleware': 400,
    'src.crawlers.common.middlewares.HeadersMiddleware': 410,
    'src.crawlers.common.middlewares.CloudflareBypassMiddleware': 420,
    
    # Retry middleware
    'scrapy.downloadermiddlewares.retry.RetryMiddleware': None,
    'src.crawlers.common.middlewares.CustomRetryMiddleware': 550,
    
    # Proxy middleware (disabled by default)
    # 'src.crawlers.common.middlewares.ProxyRotationMiddleware': 410,
}

# Enable or disable extensions
# See https://docs.scrapy.org/en/latest/topics/extensions.html
EXTENSIONS = {
    'scrapy.extensions.telnet.TelnetConsole': None,
}

# Configure item pipelines
# See https://docs.scrapy.org/en/latest/topics/item-pipeline.html
ITEM_PIPELINES = {
    'src.crawlers.common.pipelines.ValidationPipeline': 100,
    'src.crawlers.common.pipelines.DuplicatesPipeline': 200,
    'src.crawlers.common.pipelines.CleaningPipeline': 250,
    'src.crawlers.common.pipelines.MongoPipeline': 300,
    # 'src.crawlers.common.pipelines.LoggingPipeline': 400,  # Optional
}

# Enable and configure the AutoThrottle extension (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/autothrottle.html
AUTOTHROTTLE_ENABLED = True
# The initial download delay
AUTOTHROTTLE_START_DELAY = 1
# The maximum download delay to be set in case of high latencies
AUTOTHROTTLE_MAX_DELAY = 10
# The average number of requests Scrapy should be sending in parallel to
# each remote server
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0
# Enable showing throttle stats for every response received:
# AUTOTHROTTLE_DEBUG = False

# Enable and configure HTTP caching (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html#httpcache-middleware-settings
HTTPCACHE_ENABLED = False
# HTTPCACHE_EXPIRATION_SECS = 0
# HTTPCACHE_DIR = 'httpcache'
# HTTPCACHE_IGNORE_HTTP_CODES = []
# HTTPCACHE_STORAGE = 'scrapy.extensions.httpcache.FilesystemCacheStorage'

# Retry settings
RETRY_ENABLED = RETRY_ENABLED
RETRY_TIMES = RETRY_TIMES
RETRY_HTTP_CODES = RETRY_HTTP_CODES

# Download timeout
DOWNLOAD_TIMEOUT = DOWNLOAD_TIMEOUT

# Log settings
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
LOG_FORMAT = '%(asctime)s [%(name)s] %(levelname)s: %(message)s'
LOG_DATEFORMAT = '%Y-%m-%d %H:%M:%S'

# Feed exports (optional - export to file)
# FEEDS = {
#     'output/jobs_%(time)s.json': {
#         'format': 'json',
#         'encoding': 'utf8',
#         'store_empty': False,
#         'fields': ['url', 'title', 'company', 'salary_raw', 'location'],
#     },
# }

# Set settings whose default value is deprecated to a future-proof value
REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
FEED_EXPORT_ENCODING = "utf-8"
