"""
Research Agent MCP Server

This server handles research tasks for government processes including:
- Process requirement research
- Official website discovery
- Document requirement analysis
- Step-by-step guide generation
"""

import asyncio
import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent, Tool

# Import shared modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared import (
    Logger, ConfigManager, WebUtils, TextProcessor, ValidationUtils,
    ResearchResult, ProcessRequirement, WebsiteInfo, Document, DocumentType,
    Priority, generate_correlation_id
)

# Initialize configuration and logging
config = ConfigManager()
logger = Logger.setup_logger("research_agent", config.get("LOG_LEVEL", "INFO"))

# Create the MCP server
mcp = FastMCP(
    name="Government Research Agent",
    instructions="Research government processes, requirements, and official websites for form filling assistance."
)

# Global utilities
web_utils = None


async def initialize_utils():
    """Initialize utilities that require async setup."""
    global web_utils
    if web_utils is None:
        web_utils = WebUtils(timeout=int(config.get("BROWSER_TIMEOUT", "30000")) // 1000)


@mcp.tool()
async def research_government_process(
    query: str,
    state: Optional[str] = None,
    priority: str = "medium"
) -> Dict[str, Any]:
    """
    Research a government process and provide comprehensive information.
    
    Args:
        query: Natural language query like "apply for PAN card" or "driving license Maharashtra"
        state: Optional state/region for state-specific processes
        priority: Priority level (low, medium, high, urgent)
    
    Returns:
        Complete research result with process info, requirements, and websites
    """
    await initialize_utils()
    
    try:
        logger.info(f"Researching government process: {query}")
        
        # Parse the query to understand the service needed
        service_info = _parse_service_query(query, state)
        
        # Research official websites
        official_websites = await _find_official_websites(service_info)
        
        # Get process requirements
        requirements = await _get_process_requirements(service_info, official_websites)
        
        # Generate step-by-step guide
        guide_steps = _generate_process_guide(service_info, requirements)
        
        # Create research result
        result = ResearchResult(
            query=query,
            process_info=requirements,
            official_websites=official_websites,
            step_by_step_guide=guide_steps,
            estimated_time=_estimate_completion_time(requirements),
            difficulty_level=Priority(priority),
            alternative_methods=_find_alternative_methods(service_info)
        )
        
        logger.info(f"Research completed for: {query}")
        
        return {
            "success": True,
            "correlation_id": generate_correlation_id(),
            "result": result.model_dump(),
            "message": f"Research completed for {service_info['service_name']}"
        }
        
    except Exception as e:
        logger.error(f"Error researching process {query}: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "Failed to research the government process"
        }


@mcp.tool()
async def find_official_websites(
    service_name: str,
    state: Optional[str] = None,
    verify_legitimacy: bool = True
) -> Dict[str, Any]:
    """
    Find and verify official government websites for a specific service.
    
    Args:
        service_name: Name of the government service
        state: State/region for state-specific services
        verify_legitimacy: Whether to verify website legitimacy
    
    Returns:
        List of official websites with reliability scores
    """
    await initialize_utils()
    
    try:
        logger.info(f"Finding official websites for: {service_name}")
        
        # Construct search queries
        search_queries = _build_website_search_queries(service_name, state)
        
        websites = []
        for query in search_queries:
            # Search for websites
            search_results = await web_utils.search_google(query, num_results=10)
            
            # Filter and verify government websites
            for result in search_results:
                if ValidationUtils.is_government_website(result['url']):
                    website_info = await _analyze_website(result['url'], service_name)
                    if website_info:
                        websites.append(website_info)
        
        # Remove duplicates and rank by reliability
        unique_websites = _deduplicate_and_rank_websites(websites)
        
        logger.info(f"Found {len(unique_websites)} official websites")
        
        return {
            "success": True,
            "websites": [w.model_dump() for w in unique_websites],
            "total_found": len(unique_websites),
            "search_queries_used": search_queries
        }
        
    except Exception as e:
        logger.error(f"Error finding websites for {service_name}: {e}")
        return {
            "success": False,
            "error": str(e),
            "websites": []
        }


@mcp.tool()
async def get_document_requirements(
    service_name: str,
    user_category: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get detailed document requirements for a government service.
    
    Args:
        service_name: Name of the government service
        user_category: User category (e.g., "individual", "minor", "senior_citizen")
    
    Returns:
        Detailed list of required documents with specifications
    """
    try:
        logger.info(f"Getting document requirements for: {service_name}")
        
        # Get base requirements from knowledge base
        base_requirements = _get_base_document_requirements(service_name)
        
        # Customize based on user category
        if user_category:
            base_requirements = _customize_requirements_for_category(
                base_requirements, user_category
            )
        
        # Add format specifications
        detailed_requirements = _add_document_specifications(base_requirements)
        
        return {
            "success": True,
            "service": service_name,
            "user_category": user_category,
            "documents": [doc.model_dump() for doc in detailed_requirements],
            "total_documents": len(detailed_requirements),
            "mandatory_count": sum(1 for doc in detailed_requirements if doc.required)
        }
        
    except Exception as e:
        logger.error(f"Error getting document requirements: {e}")
        return {
            "success": False,
            "error": str(e),
            "documents": []
        }


@mcp.tool()
async def analyze_website_forms(website_url: str) -> Dict[str, Any]:
    """
    Analyze forms available on a government website.
    
    Args:
        website_url: URL of the government website to analyze
    
    Returns:
        Analysis of forms, fields, and requirements found on the website
    """
    await initialize_utils()
    
    try:
        logger.info(f"Analyzing website forms: {website_url}")
        
        # Fetch and analyze the website
        website_info = await web_utils.extract_website_info(website_url)
        
        # If the website has forms, get more details
        if website_info.get('forms_count', 0) > 0:
            form_details = await _analyze_website_forms_detailed(website_url)
        else:
            form_details = []
        
        return {
            "success": True,
            "website_url": website_url,
            "website_info": website_info,
            "forms_found": len(form_details),
            "form_details": form_details,
            "is_government_site": ValidationUtils.is_government_website(website_url)
        }
        
    except Exception as e:
        logger.error(f"Error analyzing website {website_url}: {e}")
        return {
            "success": False,
            "error": str(e),
            "forms_found": 0
        }


# Helper functions

def _parse_service_query(query: str, state: Optional[str] = None) -> Dict[str, Any]:
    """Parse user query to understand the service needed."""
    query_lower = query.lower()
    
    # Service mapping based on keywords
    service_mapping = {
        'pan': {'name': 'PAN Card', 'type': 'identity', 'department': 'Income Tax'},
        'driving license': {'name': 'Driving License', 'type': 'license', 'department': 'Transport'},
        'passport': {'name': 'Passport', 'type': 'identity', 'department': 'External Affairs'},
        'voter id': {'name': 'Voter ID', 'type': 'identity', 'department': 'Election Commission'},
        'ration card': {'name': 'Ration Card', 'type': 'welfare', 'department': 'Food & Civil Supplies'},
        'birth certificate': {'name': 'Birth Certificate', 'type': 'certificate', 'department': 'Municipal'},
    }
    
    # Find matching service
    for keyword, info in service_mapping.items():
        if keyword in query_lower:
            return {
                'service_name': info['name'],
                'service_type': info['type'],
                'department': info['department'],
                'state': state,
                'query': query,
                'keywords': [keyword]
            }
    
    # Default fallback
    return {
        'service_name': query.title(),
        'service_type': 'general',
        'department': 'Government',
        'state': state,
        'query': query,
        'keywords': []
    }


async def _find_official_websites(service_info: Dict[str, Any]) -> List[WebsiteInfo]:
    """Find official websites for a service."""
    service_name = service_info['service_name']
    state = service_info.get('state')
    
    # Known official websites mapping
    known_websites = {
        'PAN Card': [
            {
                'name': 'NSDL PAN Services',
                'url': 'https://tin.tin.nsdl.com/pantan/StatusTrack.html',
                'description': 'Official NSDL portal for PAN card services',
                'department': 'NSDL',
                'services': ['Apply PAN', 'Track PAN', 'Correct PAN'],
                'reliability_score': 0.95
            },
            {
                'name': 'UTI PAN Services',
                'url': 'https://pan.utiitsl.com/PAN/index.jsp',
                'description': 'Official UTI portal for PAN card services',
                'department': 'UTI Infrastructure',
                'services': ['Apply PAN', 'Track PAN', 'Update PAN'],
                'reliability_score': 0.95
            }
        ],
        'Driving License': [
            {
                'name': 'Parivahan Sewa',
                'url': 'https://parivahan.gov.in/parivahan/',
                'description': 'Official portal for transport related services',
                'department': 'Ministry of Road Transport',
                'services': ['Apply DL', 'Renew DL', 'International Driving Permit'],
                'reliability_score': 0.9
            }
        ]
    }
    
    websites = []
    if service_name in known_websites:
        for site_data in known_websites[service_name]:
            website = WebsiteInfo(
                name=site_data['name'],
                url=site_data['url'],
                description=site_data['description'],
                department=site_data['department'],
                state=state,
                services=site_data['services'],
                reliability_score=site_data['reliability_score'],
                last_verified=datetime.now()
            )
            websites.append(website)
    
    return websites


async def _get_process_requirements(
    service_info: Dict[str, Any], 
    websites: List[WebsiteInfo]
) -> ProcessRequirement:
    """Get detailed process requirements."""
    service_name = service_info['service_name']
    
    # Get base requirements from knowledge base
    base_requirements = _get_base_process_requirements(service_name)
    
    return base_requirements


def _get_base_process_requirements(service_name: str) -> ProcessRequirement:
    """Get base process requirements from knowledge base."""
    
    # PAN Card requirements
    if 'pan' in service_name.lower():
        documents = [
            Document(
                type=DocumentType.PHOTO,
                name="Passport-size photograph",
                description="Recent color photograph with white background",
                format_requirements="JPG/PNG, size between 10KB-70KB, dimensions 3.5cm x 4.5cm",
                size_limit="70KB"
            ),
            Document(
                type=DocumentType.SIGNATURE,
                name="Signature",
                description="Digital signature on white paper",
                format_requirements="JPG/PNG, size between 10KB-70KB",
                size_limit="70KB"
            ),
            Document(
                type=DocumentType.ID_PROOF,
                name="Identity Proof",
                description="Any government issued photo ID",
                required=True
            ),
            Document(
                type=DocumentType.ADDRESS_PROOF,
                name="Address Proof",
                description="Document showing current residential address",
                required=True
            ),
            Document(
                type=DocumentType.AGE_PROOF,
                name="Date of Birth Proof",
                description="Document showing date of birth",
                required=True
            )
        ]
        
        return ProcessRequirement(
            process_name="PAN Card Application",
            description="Apply for new PAN (Permanent Account Number) card",
            documents_required=documents,
            eligibility_criteria=[
                "Must be Indian citizen or eligible person",
                "Should not already have a PAN card",
                "Age 18+ (for individual application)"
            ],
            fees="₹93 + GST for Indian addresses, ₹864 + GST for foreign addresses",
            processing_time="15-20 working days",
            important_notes=[
                "PAN is mandatory for financial transactions above ₹50,000",
                "Linking with Aadhaar is mandatory",
                "Keep acknowledgment number for tracking"
            ]
        )
    
    # Driving License requirements
    elif 'driving' in service_name.lower():
        documents = [
            Document(
                type=DocumentType.PHOTO,
                name="Passport-size photographs",
                description="3 recent color photographs",
                required=True
            ),
            Document(
                type=DocumentType.AGE_PROOF,
                name="Age Proof",
                description="Birth certificate, school certificate, or passport",
                required=True
            ),
            Document(
                type=DocumentType.ADDRESS_PROOF,
                name="Address Proof",
                description="Aadhaar, voter ID, or utility bill",
                required=True
            ),
            Document(
                type=DocumentType.OTHER,
                name="Medical Certificate",
                description="Medical fitness certificate from authorized doctor",
                required=True
            )
        ]
        
        return ProcessRequirement(
            process_name="Driving License Application",
            description="Apply for new driving license",
            documents_required=documents,
            eligibility_criteria=[
                "Minimum age 18 for light motor vehicle",
                "Minimum age 20 for commercial vehicle",
                "Should have learner's license",
                "Must pass driving test"
            ],
            fees="₹200 for LMV, ₹300 for commercial vehicle",
            processing_time="30 days after driving test",
            important_notes=[
                "Learner's license must be obtained first",
                "Valid for 30 days for practice",
                "Driving test appointment required"
            ]
        )
    
    # Default fallback
    return ProcessRequirement(
        process_name=service_name,
        description=f"Government service: {service_name}",
        documents_required=[],
        eligibility_criteria=["Check official website for specific requirements"],
        fees="Check official website",
        processing_time="Varies",
        important_notes=["Visit official government website for accurate information"]
    )


def _generate_process_guide(
    service_info: Dict[str, Any], 
    requirements: ProcessRequirement
) -> List[str]:
    """Generate step-by-step guide for the process."""
    service_name = service_info['service_name']
    
    if 'pan' in service_name.lower():
        return [
            "1. Gather required documents (photo, signature, ID proof, address proof, age proof)",
            "2. Choose application mode: NSDL or UTI official website",
            "3. Fill Form 49A online with accurate personal details", 
            "4. Upload digital copies of all required documents",
            "5. Review all entered information carefully",
            "6. Pay application fee online (₹93 + GST)",
            "7. Submit application and note down acknowledgment number",
            "8. Download and print acknowledgment receipt",
            "9. Track application status using acknowledgment number",
            "10. Receive PAN card by post within 15-20 working days"
        ]
    
    elif 'driving' in service_name.lower():
        return [
            "1. Apply for Learner's License first (if not done)",
            "2. Gather required documents and photographs",
            "3. Get medical fitness certificate from authorized doctor",
            "4. Visit official Parivahan website or RTO office",
            "5. Fill driving license application form online",
            "6. Upload all required documents",
            "7. Pay application fees online",
            "8. Book slot for driving test",
            "9. Appear for driving test on scheduled date",
            "10. Collect driving license after passing test"
        ]
    
    # Default guide
    return [
        "1. Research specific requirements on official government website",
        "2. Gather all necessary documents",
        "3. Fill application form accurately",
        "4. Pay required fees",
        "5. Submit application",
        "6. Track application status",
        "7. Collect document/certificate"
    ]


def _estimate_completion_time(requirements: ProcessRequirement) -> str:
    """Estimate total time to complete the process."""
    if requirements.processing_time:
        return f"Processing: {requirements.processing_time}, Total time including preparation: Add 2-3 days"
    return "Check official website for processing timeline"


def _find_alternative_methods(service_info: Dict[str, Any]) -> List[str]:
    """Find alternative methods for the service."""
    service_name = service_info['service_name']
    
    alternatives = {
        'PAN Card': [
            "Apply through authorized PAN centers",
            "Submit physical application at NSDL/UTI offices",
            "Apply through Common Service Centers (CSC)"
        ],
        'Driving License': [
            "Apply directly at RTO office",
            "Use driving school services for assisted application",
            "Apply through Common Service Centers"
        ]
    }
    
    return alternatives.get(service_name, ["Visit local government office for offline application"])


def _build_website_search_queries(service_name: str, state: Optional[str] = None) -> List[str]:
    """Build search queries for finding official websites."""
    base_queries = [
        f"{service_name} official website government india",
        f"{service_name} online application gov.in",
        f"apply {service_name} official portal"
    ]
    
    if state:
        base_queries.extend([
            f"{service_name} {state} government official",
            f"{service_name} application {state} gov.in"
        ])
    
    return base_queries


async def _analyze_website(url: str, service_name: str) -> Optional[WebsiteInfo]:
    """Analyze a website for relevance and legitimacy."""
    try:
        website_info = await web_utils.extract_website_info(url)
        gov_info = ValidationUtils.extract_government_info(url)
        
        # Calculate reliability score
        reliability_score = 0.5
        if ValidationUtils.is_government_website(url):
            reliability_score += 0.3
        if service_name.lower() in website_info.get('title', '').lower():
            reliability_score += 0.2
        
        return WebsiteInfo(
            name=website_info.get('title', 'Government Website'),
            url=url,
            description=website_info.get('meta_description', ''),
            department=gov_info.get('department', 'Government'),
            services=[gov_info.get('service', service_name)],
            reliability_score=min(reliability_score, 1.0),
            last_verified=datetime.now()
        )
    except Exception as e:
        logger.error(f"Error analyzing website {url}: {e}")
        return None


def _deduplicate_and_rank_websites(websites: List[WebsiteInfo]) -> List[WebsiteInfo]:
    """Remove duplicates and rank websites by reliability."""
    # Remove duplicates based on URL
    seen_urls = set()
    unique_websites = []
    
    for website in websites:
        if str(website.url) not in seen_urls:
            seen_urls.add(str(website.url))
            unique_websites.append(website)
    
    # Sort by reliability score (highest first)
    unique_websites.sort(key=lambda w: w.reliability_score, reverse=True)
    
    return unique_websites[:5]  # Return top 5


def _get_base_document_requirements(service_name: str) -> List[Document]:
    """Get base document requirements for a service."""
    # This would typically come from a knowledge base
    # For now, return the documents from process requirements
    requirements = _get_base_process_requirements(service_name)
    return requirements.documents_required


def _customize_requirements_for_category(
    documents: List[Document], 
    category: str
) -> List[Document]:
    """Customize document requirements based on user category."""
    # This is where you'd implement category-specific logic
    # For example, minors might need guardian consent, etc.
    return documents


def _add_document_specifications(documents: List[Document]) -> List[Document]:
    """Add detailed specifications to documents."""
    # Add more detailed format requirements, size limits, etc.
    return documents


async def _analyze_website_forms_detailed(url: str) -> List[Dict[str, Any]]:
    """Perform detailed analysis of forms on a website."""
    # This would involve deeper analysis of form fields, validation, etc.
    # For now, return basic info
    return [{
        "form_name": "Application Form",
        "fields_count": 0,
        "has_file_upload": False,
        "requires_payment": False
    }]


# Cleanup function
@mcp.tool()
async def cleanup_resources() -> Dict[str, Any]:
    """Clean up any resources used by the research agent."""
    global web_utils
    if web_utils:
        await web_utils.close()
        web_utils = None
    
    return {"success": True, "message": "Resources cleaned up successfully"}


def main():
    """Main entry point for the research agent."""
    logger.info("Starting Government Research Agent MCP Server...")
    
    try:
        # Run the MCP server
        mcp.run(transport="stdio")
    except KeyboardInterrupt:
        logger.info("Shutting down Research Agent...")
    except Exception as e:
        logger.error(f"Error running Research Agent: {e}")
        raise


if __name__ == "__main__":
    main()
