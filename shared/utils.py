"""
Shared utilities for the AI Form Filling Agent.

Common functions and utilities used across all MCP servers.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup


class Logger:
    """Centralized logging configuration."""
    
    @staticmethod
    def setup_logger(name: str, level: str = "INFO") -> logging.Logger:
        """Set up a logger with consistent formatting."""
        logger = logging.getLogger(name)
        logger.setLevel(getattr(logging, level.upper()))
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger


class ConfigManager:
    """Configuration management for all agents."""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or os.path.join(os.getcwd(), '.env')
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from environment and .env file."""
        config = {}
        
        # Load from .env file if it exists
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        config[key.strip()] = value.strip()
        
        # Override with environment variables
        config.update(os.environ)
        
        return config
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self.config.get(key, default)
    
    def get_bool(self, key: str, default: bool = False) -> bool:
        """Get boolean configuration value."""
        value = self.get(key, str(default)).lower()
        return value in ('true', '1', 'yes', 'on')
    
    def get_int(self, key: str, default: int = 0) -> int:
        """Get integer configuration value."""
        try:
            return int(self.get(key, default))
        except (ValueError, TypeError):
            return default


class WebUtils:
    """Web scraping and HTTP utilities."""
    
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.session = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout),
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
        )
    
    async def fetch_page(self, url: str) -> Optional[str]:
        """Fetch HTML content from a URL."""
        try:
            response = await self.session.get(url)
            response.raise_for_status()
            return response.text
        except Exception as e:
            logging.error(f"Error fetching {url}: {e}")
            return None
    
    async def search_google(self, query: str, num_results: int = 10) -> List[Dict[str, str]]:
        """Search Google and return results."""
        try:
            # This is a simplified implementation
            # In production, use Google Custom Search API or similar
            search_url = f"https://www.google.com/search?q={query}&num={num_results}"
            html = await self.fetch_page(search_url)
            
            if not html:
                return []
            
            soup = BeautifulSoup(html, 'html.parser')
            results = []
            
            for result in soup.find_all('div', class_='yuRUbf'):
                title_elem = result.find('h3')
                link_elem = result.find('a')
                
                if title_elem and link_elem:
                    results.append({
                        'title': title_elem.get_text(),
                        'url': link_elem.get('href', ''),
                        'snippet': ''  # Can be enhanced
                    })
            
            return results
        except Exception as e:
            logging.error(f"Error searching Google: {e}")
            return []
    
    async def extract_website_info(self, url: str) -> Dict[str, Any]:
        """Extract basic information from a website."""
        html = await self.fetch_page(url)
        if not html:
            return {}
        
        soup = BeautifulSoup(html, 'html.parser')
        
        return {
            'title': soup.title.string if soup.title else '',
            'meta_description': self._get_meta_content(soup, 'description'),
            'meta_keywords': self._get_meta_content(soup, 'keywords'),
            'forms_count': len(soup.find_all('form')),
            'links_count': len(soup.find_all('a')),
            'domain': urlparse(url).netloc
        }
    
    def _get_meta_content(self, soup: BeautifulSoup, name: str) -> str:
        """Extract meta tag content."""
        meta = soup.find('meta', attrs={'name': name})
        return meta.get('content', '') if meta else ''
    
    async def close(self):
        """Close the HTTP session."""
        await self.session.aclose()


class FileManager:
    """File and directory management utilities."""
    
    def __init__(self, base_dir: Optional[str] = None):
        # Use project root directory instead of current working directory
        if base_dir:
            self.base_dir = Path(base_dir)
        else:
            # Try to find project root by looking for pyproject.toml
            current = Path(__file__).resolve()
            while current.parent != current:
                if (current / 'pyproject.toml').exists():
                    self.base_dir = current
                    break
                current = current.parent
            else:
                # Fallback to directory containing this file
                self.base_dir = Path(__file__).resolve().parent.parent
        
        self.downloads_dir = self.base_dir / 'downloads'
        self.screenshots_dir = self.base_dir / 'screenshots'
        self.logs_dir = self.base_dir / 'logs'
        
        # Create directories if they don't exist, with error handling
        for directory in [self.downloads_dir, self.screenshots_dir, self.logs_dir]:
            try:
                directory.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                import logging
                logging.warning(f"Could not create directory {directory}: {e}")
                # Use a temp directory as fallback
                import tempfile
                temp_dir = Path(tempfile.gettempdir()) / "ai_form_agent" / directory.name
                temp_dir.mkdir(parents=True, exist_ok=True)
                if directory == self.downloads_dir:
                    self.downloads_dir = temp_dir
                elif directory == self.screenshots_dir:
                    self.screenshots_dir = temp_dir
                elif directory == self.logs_dir:
                    self.logs_dir = temp_dir
    
    def generate_filename(self, prefix: str, extension: str) -> str:
        """Generate a unique filename with timestamp."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        return f"{prefix}_{timestamp}_{unique_id}.{extension}"
    
    def save_json(self, data: Any, filename: str, directory: Optional[Path] = None) -> Path:
        """Save data as JSON file."""
        directory = directory or self.base_dir
        file_path = directory / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        
        return file_path
    
    def load_json(self, filename: str, directory: Optional[Path] = None) -> Any:
        """Load data from JSON file."""
        directory = directory or self.base_dir
        file_path = directory / filename
        
        if not file_path.exists():
            return None
        
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def get_file_hash(self, file_path: Path) -> str:
        """Get SHA256 hash of a file."""
        hash_sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()


class TextProcessor:
    """Text processing and validation utilities."""
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Clean and normalize text."""
        if not text:
            return ""
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text.strip())
        
        # Remove special characters but keep basic punctuation
        text = re.sub(r'[^\w\s\-.,!?()]', '', text)
        
        return text
    
    @staticmethod
    def extract_urls(text: str) -> List[str]:
        """Extract URLs from text."""
        url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        return re.findall(url_pattern, text)
    
    @staticmethod
    def extract_phone_numbers(text: str) -> List[str]:
        """Extract Indian phone numbers from text."""
        phone_pattern = r'(\+91|91)?[-.\s]?[6-9]\d{9}'
        return re.findall(phone_pattern, text)
    
    @staticmethod
    def extract_emails(text: str) -> List[str]:
        """Extract email addresses from text."""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        return re.findall(email_pattern, text)
    
    @staticmethod
    def format_indian_phone(phone: str) -> str:
        """Format Indian phone number consistently."""
        # Remove all non-digit characters
        digits = re.sub(r'\D', '', phone)
        
        # Handle different formats
        if digits.startswith('91') and len(digits) == 12:
            digits = digits[2:]
        elif digits.startswith('+91'):
            digits = digits[3:]
        
        if len(digits) == 10 and digits[0] in '6789':
            return f"+91 {digits[:5]} {digits[5:]}"
        
        return phone  # Return original if invalid


class ValidationUtils:
    """Validation utilities for common data types."""
    
    @staticmethod
    def is_valid_url(url: str) -> bool:
        """Check if URL is valid."""
        try:
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False
    
    @staticmethod
    def is_government_website(url: str) -> bool:
        """Check if URL appears to be a government website."""
        gov_domains = ['.gov.in', '.nic.in', '.india.gov.in']
        gov_keywords = ['nsdl', 'uti', 'irctc', 'epfo', 'income']
        
        url_lower = url.lower()
        
        # Check for official government domains
        for domain in gov_domains:
            if domain in url_lower:
                return True
        
        # Check for known government service keywords
        for keyword in gov_keywords:
            if keyword in url_lower:
                return True
        
        return False
    
    @staticmethod
    def extract_government_info(url: str) -> Dict[str, str]:
        """Extract government service information from URL."""
        domain = urlparse(url).netloc.lower()
        
        service_mapping = {
            'incometax.gov.in': {'service': 'Income Tax', 'department': 'Income Tax Department'},
            'pan.utiitsl.com': {'service': 'PAN Card', 'department': 'UTI Infrastructure'},
            'tin.tin.nsdl.com': {'service': 'PAN Card', 'department': 'NSDL'},
            'parivahan.gov.in': {'service': 'Driving License', 'department': 'Transport Department'},
            'epfindia.gov.in': {'service': 'PF Services', 'department': 'EPFO'},
            'passportindia.gov.in': {'service': 'Passport', 'department': 'MEA'}
        }
        
        for known_domain, info in service_mapping.items():
            if known_domain in domain:
                return info
        
        return {'service': 'Government Service', 'department': 'Government of India'}


async def rate_limit(calls_per_second: float = 1.0):
    """Simple rate limiting utility."""
    await asyncio.sleep(1.0 / calls_per_second)


def generate_session_id() -> str:
    """Generate a unique session ID."""
    return str(uuid.uuid4())


def generate_correlation_id() -> str:
    """Generate a correlation ID for tracking requests."""
    return str(uuid.uuid4())[:8]
