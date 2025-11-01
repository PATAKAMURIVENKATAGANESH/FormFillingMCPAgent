"""
Automation Agent MCP Server

This server handles web automation tasks for form filling including:
- Website navigation and form detection
- Form field filling and validation
- Document upload automation
- OTP and verification handling
- Multi-step form workflows
"""

import asyncio
import base64
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent

# Import shared modules
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared import (
    Logger, ConfigManager, FileManager, TextProcessor, ValidationUtils,
    FormSession, FormField, AutomationAction, AutomationResult, UserInput,
    ProcessStatus, generate_session_id, generate_correlation_id
)

# Initialize configuration and logging
config = ConfigManager()
logger = Logger.setup_logger("automation_agent", config.get("LOG_LEVEL", "INFO"))

# Create the MCP server
mcp = FastMCP(
    name="Form Automation Agent",
    instructions="Automate form filling, navigation, and document uploads for government websites."
)

# Global browser instance
browser = None
file_manager = FileManager()


async def initialize_browser():
    """Initialize Playwright browser instance."""
    global browser
    if browser is None:
        try:
            from playwright.async_api import async_playwright
            
            playwright = await async_playwright().start()
            browser = await playwright.chromium.launch(
                headless=config.get_bool("HEADLESS_BROWSER", False),
                args=['--no-sandbox', '--disable-dev-shm-usage']
            )
            logger.info("Browser initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize browser: {e}")
            raise


@mcp.tool()
async def start_form_session(
    website_url: str,
    form_name: str = "Application Form",
    session_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Start a new form filling session on a website.
    
    Args:
        website_url: URL of the website containing the form
        form_name: Name/description of the form to fill
        session_id: Optional existing session ID to resume
    
    Returns:
        Session information and initial page analysis
    """
    await initialize_browser()
    
    try:
        session_id = session_id or generate_session_id()
        logger.info(f"Starting form session {session_id} for {website_url}")
        
        # Create new browser context and page
        context = await browser.new_context()
        page = await context.new_page()
        
        # Navigate to the website
        await page.goto(website_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)  # Wait for dynamic content
        
        # Analyze the page for forms
        forms_analysis = await _analyze_page_forms(page)
        
        # Take initial screenshot
        screenshot_path = await _take_screenshot(page, f"session_{session_id}_start")
        
        # Create form session
        session = FormSession(
            session_id=session_id,
            website_url=website_url,
            form_name=form_name,
            fields=[],
            documents=[],
            status=ProcessStatus.IN_PROGRESS
        )
        
        # Store session context (in a real implementation, use proper session storage)
        _store_browser_context(session_id, context, page)
        
        return {
            "success": True,
            "session_id": session_id,
            "website_url": website_url,
            "forms_found": len(forms_analysis.get("forms", [])),
            "form_analysis": forms_analysis,
            "screenshot_path": str(screenshot_path),
            "message": f"Form session started successfully"
        }
        
    except Exception as e:
        logger.error(f"Error starting form session: {e}")
        return {
            "success": False,
            "error": str(e),
            "message": "Failed to start form session"
        }


@mcp.tool()
async def detect_and_analyze_form(session_id: str) -> Dict[str, Any]:
    """
    Detect and analyze forms on the current page.
    
    Args:
        session_id: Active session ID
    
    Returns:
        Detailed analysis of forms and fields found
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Analyzing forms for session {session_id}")
        
        # Get detailed form analysis
        forms_data = await _get_detailed_form_analysis(page)
        
        # Convert to FormField objects
        form_fields = []
        for form in forms_data:
            for field_data in form.get("fields", []):
                field = FormField(
                    name=field_data.get("name", ""),
                    type=field_data.get("type", "text"),
                    label=field_data.get("label", ""),
                    required=field_data.get("required", False),
                    placeholder=field_data.get("placeholder"),
                    options=field_data.get("options"),
                    help_text=field_data.get("help_text")
                )
                form_fields.append(field)
        
        return {
            "success": True,
            "session_id": session_id,
            "forms_count": len(forms_data),
            "total_fields": len(form_fields),
            "forms_analysis": forms_data,
            "form_fields": [field.model_dump() for field in form_fields]
        }
        
    except Exception as e:
        logger.error(f"Error analyzing forms: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def fill_form_field(
    session_id: str,
    field_selector: str,
    value: str,
    field_type: str = "text",
    verify_input: bool = True
) -> Dict[str, Any]:
    """
    Fill a specific form field with the provided value.
    
    Args:
        session_id: Active session ID
        field_selector: CSS selector or field identifier
        value: Value to fill in the field
        field_type: Type of field (text, email, select, etc.)
        verify_input: Whether to verify the input was successful
    
    Returns:
        Result of the field filling operation
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Filling field {field_selector} with value in session {session_id}")
        
        # Wait for field to be available
        await page.wait_for_selector(field_selector, timeout=10000)
        
        # Handle different field types
        if field_type == "text" or field_type == "email" or field_type == "password":
            await page.fill(field_selector, value)
        elif field_type == "select":
            await page.select_option(field_selector, value)
        elif field_type == "radio":
            await page.check(field_selector)
        elif field_type == "checkbox":
            if value.lower() in ['true', '1', 'yes']:
                await page.check(field_selector)
            else:
                await page.uncheck(field_selector)
        else:
            # Default to fill for unknown types
            await page.fill(field_selector, value)
        
        # Verify input if requested
        verification_result = None
        if verify_input:
            verification_result = await _verify_field_input(page, field_selector, value, field_type)
        
        # Take screenshot after filling
        screenshot_path = await _take_screenshot(page, f"field_filled_{int(time.time())}")
        
        return {
            "success": True,
            "session_id": session_id,
            "field_selector": field_selector,
            "value_filled": value,
            "field_type": field_type,
            "verification": verification_result,
            "screenshot_path": str(screenshot_path)
        }
        
    except Exception as e:
        logger.error(f"Error filling form field: {e}")
        return {
            "success": False,
            "error": str(e),
            "field_selector": field_selector
        }


@mcp.tool()
async def upload_document(
    session_id: str,
    file_input_selector: str,
    file_path: str,
    document_type: str = "general"
) -> Dict[str, Any]:
    """
    Upload a document to a file input field.
    
    Args:
        session_id: Active session ID
        file_input_selector: CSS selector for the file input
        file_path: Path to the file to upload
        document_type: Type of document being uploaded
    
    Returns:
        Result of the upload operation
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Uploading document {file_path} in session {session_id}")
        
        # Verify file exists
        if not Path(file_path).exists():
            return {"success": False, "error": f"File not found: {file_path}"}
        
        # Wait for file input
        await page.wait_for_selector(file_input_selector, timeout=10000)
        
        # Upload file
        await page.set_input_files(file_input_selector, file_path)
        
        # Wait a moment for upload processing
        await page.wait_for_timeout(2000)
        
        # Check for upload success indicators
        upload_status = await _check_upload_status(page)
        
        # Take screenshot
        screenshot_path = await _take_screenshot(page, f"document_uploaded_{int(time.time())}")
        
        return {
            "success": True,
            "session_id": session_id,
            "file_path": file_path,
            "document_type": document_type,
            "upload_status": upload_status,
            "screenshot_path": str(screenshot_path)
        }
        
    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path
        }


@mcp.tool()
async def handle_otp_verification(
    session_id: str,
    otp_input_selector: str,
    request_otp_button: Optional[str] = None,
    submit_button_selector: Optional[str] = None
) -> Dict[str, Any]:
    """
    Handle OTP verification process.
    
    Args:
        session_id: Active session ID
        otp_input_selector: CSS selector for OTP input field
        request_otp_button: CSS selector for request OTP button (optional)
        submit_button_selector: CSS selector for submit button (optional)
    
    Returns:
        Status of OTP handling process
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Handling OTP verification in session {session_id}")
        
        # Request OTP if button provided
        if request_otp_button:
            await page.click(request_otp_button)
            await page.wait_for_timeout(2000)
        
        # Take screenshot for user to see current state
        screenshot_path = await _take_screenshot(page, f"otp_required_{int(time.time())}")
        
        # Wait for OTP input field to be ready
        await page.wait_for_selector(otp_input_selector, timeout=10000)
        
        return {
            "success": True,
            "session_id": session_id,
            "status": "waiting_for_otp",
            "otp_input_selector": otp_input_selector,
            "submit_button_selector": submit_button_selector,
            "screenshot_path": str(screenshot_path),
            "message": "OTP input field is ready. Please provide OTP to continue."
        }
        
    except Exception as e:
        logger.error(f"Error handling OTP verification: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def submit_otp(
    session_id: str,
    otp_code: str,
    otp_input_selector: str,
    submit_button_selector: str
) -> Dict[str, Any]:
    """
    Submit OTP code for verification.
    
    Args:
        session_id: Active session ID
        otp_code: The OTP code received by user
        otp_input_selector: CSS selector for OTP input field
        submit_button_selector: CSS selector for submit button
    
    Returns:
        Result of OTP submission
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Submitting OTP in session {session_id}")
        
        # Fill OTP
        await page.fill(otp_input_selector, otp_code)
        
        # Submit OTP
        await page.click(submit_button_selector)
        
        # Wait for response
        await page.wait_for_timeout(3000)
        
        # Check for success/error messages
        verification_result = await _check_otp_verification_result(page)
        
        # Take screenshot
        screenshot_path = await _take_screenshot(page, f"otp_submitted_{int(time.time())}")
        
        return {
            "success": verification_result.get("success", True),
            "session_id": session_id,
            "verification_result": verification_result,
            "screenshot_path": str(screenshot_path)
        }
        
    except Exception as e:
        logger.error(f"Error submitting OTP: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def navigate_to_next_step(
    session_id: str,
    next_button_selector: Optional[str] = None
) -> Dict[str, Any]:
    """
    Navigate to the next step in a multi-step form.
    
    Args:
        session_id: Active session ID
        next_button_selector: CSS selector for next/continue button
    
    Returns:
        Result of navigation and new page analysis
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Navigating to next step in session {session_id}")
        
        # Find and click next button
        if next_button_selector:
            await page.click(next_button_selector)
        else:
            # Try common next button patterns
            next_selectors = [
                'button:has-text("Next")',
                'button:has-text("Continue")',
                'input[type="submit"][value*="Next"]',
                'input[type="submit"][value*="Continue"]',
                '.next-button',
                '.continue-button'
            ]
            
            clicked = False
            for selector in next_selectors:
                try:
                    await page.click(selector, timeout=1000)
                    clicked = True
                    break
                except:
                    continue
            
            if not clicked:
                return {
                    "success": False,
                    "error": "Could not find next button",
                    "suggestion": "Please provide specific next button selector"
                }
        
        # Wait for page to load
        await page.wait_for_timeout(3000)
        
        # Analyze new page
        new_page_analysis = await _analyze_page_forms(page)
        
        # Take screenshot
        screenshot_path = await _take_screenshot(page, f"next_step_{int(time.time())}")
        
        return {
            "success": True,
            "session_id": session_id,
            "current_url": page.url,
            "new_page_analysis": new_page_analysis,
            "screenshot_path": str(screenshot_path)
        }
        
    except Exception as e:
        logger.error(f"Error navigating to next step: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def submit_form(
    session_id: str,
    submit_button_selector: Optional[str] = None,
    confirm_submission: bool = True
) -> Dict[str, Any]:
    """
    Submit the completed form.
    
    Args:
        session_id: Active session ID
        submit_button_selector: CSS selector for submit button
        confirm_submission: Whether to ask for user confirmation
    
    Returns:
        Result of form submission
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        logger.info(f"Submitting form in session {session_id}")
        
        # Take pre-submission screenshot
        pre_submit_screenshot = await _take_screenshot(page, f"pre_submit_{int(time.time())}")
        
        if confirm_submission:
            return {
                "success": True,
                "status": "confirmation_required",
                "session_id": session_id,
                "submit_button_selector": submit_button_selector,
                "screenshot_path": str(pre_submit_screenshot),
                "message": "Ready to submit form. Please confirm to proceed."
            }
        
        # Find and click submit button
        if submit_button_selector:
            await page.click(submit_button_selector)
        else:
            # Try common submit button patterns
            submit_selectors = [
                'button[type="submit"]',
                'input[type="submit"]',
                'button:has-text("Submit")',
                'button:has-text("Apply")',
                '.submit-button',
                '.apply-button'
            ]
            
            clicked = False
            for selector in submit_selectors:
                try:
                    await page.click(selector, timeout=1000)
                    clicked = True
                    break
                except:
                    continue
            
            if not clicked:
                return {
                    "success": False,
                    "error": "Could not find submit button",
                    "suggestion": "Please provide specific submit button selector"
                }
        
        # Wait for submission to process
        await page.wait_for_timeout(5000)
        
        # Check for success/error messages
        submission_result = await _check_submission_result(page)
        
        # Take post-submission screenshot
        post_submit_screenshot = await _take_screenshot(page, f"post_submit_{int(time.time())}")
        
        return {
            "success": submission_result.get("success", True),
            "session_id": session_id,
            "submission_result": submission_result,
            "current_url": page.url,
            "pre_submit_screenshot": str(pre_submit_screenshot),
            "post_submit_screenshot": str(post_submit_screenshot)
        }
        
    except Exception as e:
        logger.error(f"Error submitting form: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def confirm_and_submit_form(session_id: str, submit_button_selector: Optional[str] = None) -> Dict[str, Any]:
    """
    Confirm and actually submit the form after user approval.
    
    Args:
        session_id: Active session ID
        submit_button_selector: CSS selector for submit button
    
    Returns:
        Result of form submission
    """
    return await submit_form(session_id, submit_button_selector, confirm_submission=False)


@mcp.tool()
async def get_session_status(session_id: str) -> Dict[str, Any]:
    """
    Get the current status of a form filling session.
    
    Args:
        session_id: Session ID to check
    
    Returns:
        Current session status and information
    """
    try:
        page = _get_page_from_session(session_id)
        if not page:
            return {"success": False, "error": "Session not found"}
        
        # Take current screenshot
        screenshot_path = await _take_screenshot(page, f"status_{int(time.time())}")
        
        return {
            "success": True,
            "session_id": session_id,
            "current_url": page.url,
            "session_active": True,
            "screenshot_path": str(screenshot_path)
        }
        
    except Exception as e:
        logger.error(f"Error getting session status: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def close_session(session_id: str) -> Dict[str, Any]:
    """
    Close a form filling session and clean up resources.
    
    Args:
        session_id: Session ID to close
    
    Returns:
        Confirmation of session closure
    """
    try:
        context, page = _get_browser_context(session_id)
        if context:
            await context.close()
            _remove_browser_context(session_id)
        
        logger.info(f"Session {session_id} closed successfully")
        
        return {
            "success": True,
            "session_id": session_id,
            "message": "Session closed successfully"
        }
        
    except Exception as e:
        logger.error(f"Error closing session: {e}")
        return {
            "success": False,
            "error": str(e)
        }


# Helper functions

# Session storage (in production, use proper session management)
_browser_sessions = {}

def _store_browser_context(session_id: str, context, page):
    """Store browser context for session."""
    _browser_sessions[session_id] = {"context": context, "page": page}

def _get_browser_context(session_id: str) -> Tuple[Any, Any]:
    """Get browser context for session."""
    session_data = _browser_sessions.get(session_id)
    if session_data:
        return session_data["context"], session_data["page"]
    return None, None

def _get_page_from_session(session_id: str):
    """Get page object from session."""
    _, page = _get_browser_context(session_id)
    return page

def _remove_browser_context(session_id: str):
    """Remove browser context from storage."""
    if session_id in _browser_sessions:
        del _browser_sessions[session_id]

async def _analyze_page_forms(page) -> Dict[str, Any]:
    """Analyze forms on the current page."""
    try:
        # Get all forms
        forms = await page.query_selector_all('form')
        
        forms_data = []
        for i, form in enumerate(forms):
            # Get form attributes
            form_action = await form.get_attribute('action') or ''
            form_method = await form.get_attribute('method') or 'GET'
            
            # Get form fields
            inputs = await form.query_selector_all('input, select, textarea')
            fields = []
            
            for input_elem in inputs:
                field_type = await input_elem.get_attribute('type') or 'text'
                field_name = await input_elem.get_attribute('name') or ''
                field_id = await input_elem.get_attribute('id') or ''
                
                fields.append({
                    'type': field_type,
                    'name': field_name,
                    'id': field_id,
                    'selector': f'#{field_id}' if field_id else f'[name="{field_name}"]'
                })
            
            forms_data.append({
                'index': i,
                'action': form_action,
                'method': form_method,
                'fields_count': len(fields),
                'fields': fields
            })
        
        return {
            'forms_count': len(forms_data),
            'forms': forms_data,
            'page_url': page.url,
            'page_title': await page.title()
        }
        
    except Exception as e:
        logger.error(f"Error analyzing page forms: {e}")
        return {'forms_count': 0, 'forms': [], 'error': str(e)}

async def _get_detailed_form_analysis(page) -> List[Dict[str, Any]]:
    """Get detailed analysis of forms including field labels and validation."""
    try:
        forms_script = """
        () => {
            const forms = Array.from(document.forms);
            return forms.map((form, formIndex) => {
                const fields = Array.from(form.elements).map(element => {
                    const label = form.querySelector(`label[for="${element.id}"]`) || 
                                 element.closest('label') ||
                                 element.previousElementSibling?.tagName === 'LABEL' ? element.previousElementSibling : null;
                    
                    return {
                        name: element.name || '',
                        id: element.id || '',
                        type: element.type || element.tagName.toLowerCase(),
                        label: label ? label.textContent.trim() : '',
                        placeholder: element.placeholder || '',
                        required: element.required,
                        value: element.value || '',
                        options: element.tagName === 'SELECT' ? 
                            Array.from(element.options).map(opt => opt.text) : null
                    };
                });
                
                return {
                    index: formIndex,
                    action: form.action,
                    method: form.method,
                    fields: fields
                };
            });
        }
        """
        
        return await page.evaluate(forms_script)
        
    except Exception as e:
        logger.error(f"Error in detailed form analysis: {e}")
        return []

async def _verify_field_input(page, selector: str, expected_value: str, field_type: str) -> Dict[str, Any]:
    """Verify that field input was successful."""
    try:
        if field_type in ['text', 'email', 'password']:
            actual_value = await page.input_value(selector)
            return {
                "success": actual_value == expected_value,
                "expected": expected_value,
                "actual": actual_value
            }
        elif field_type == 'checkbox' or field_type == 'radio':
            is_checked = await page.is_checked(selector)
            expected_checked = expected_value.lower() in ['true', '1', 'yes']
            return {
                "success": is_checked == expected_checked,
                "expected": expected_checked,
                "actual": is_checked
            }
        else:
            return {"success": True, "message": "Verification not implemented for this field type"}
            
    except Exception as e:
        return {"success": False, "error": str(e)}

async def _check_upload_status(page) -> Dict[str, Any]:
    """Check for upload success indicators on the page."""
    try:
        # Look for common upload success indicators
        success_indicators = [
            '.upload-success',
            '.file-uploaded', 
            '[class*="success"]',
            'text="Upload successful"',
            'text="File uploaded"'
        ]
        
        for indicator in success_indicators:
            try:
                element = await page.wait_for_selector(indicator, timeout=2000)
                if element:
                    return {"success": True, "indicator": indicator}
            except:
                continue
        
        # Check for error indicators
        error_indicators = [
            '.upload-error',
            '.file-error',
            '[class*="error"]'
        ]
        
        for indicator in error_indicators:
            try:
                element = await page.query_selector(indicator)
                if element:
                    error_text = await element.text_content()
                    return {"success": False, "error": error_text}
            except:
                continue
        
        return {"success": True, "message": "Upload appears successful"}
        
    except Exception as e:
        return {"success": False, "error": str(e)}

async def _check_otp_verification_result(page) -> Dict[str, Any]:
    """Check OTP verification result."""
    try:
        # Wait a moment for response
        await page.wait_for_timeout(2000)
        
        # Look for success indicators
        success_selectors = [
            'text="OTP verified"',
            'text="Verification successful"', 
            '.otp-success',
            '.verification-success'
        ]
        
        for selector in success_selectors:
            try:
                element = await page.wait_for_selector(selector, timeout=1000)
                if element:
                    return {"success": True, "message": "OTP verified successfully"}
            except:
                continue
        
        # Look for error indicators
        error_selectors = [
            'text="Invalid OTP"',
            'text="OTP expired"',
            '.otp-error',
            '.verification-error'
        ]
        
        for selector in error_selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    error_text = await element.text_content()
                    return {"success": False, "error": error_text}
            except:
                continue
        
        return {"success": True, "message": "OTP submitted"}
        
    except Exception as e:
        return {"success": False, "error": str(e)}

async def _check_submission_result(page) -> Dict[str, Any]:
    """Check form submission result."""
    try:
        # Wait for response
        await page.wait_for_timeout(3000)
        
        # Look for success indicators
        success_indicators = [
            'text="Application submitted"',
            'text="Form submitted successfully"',
            'text="Thank you"',
            '.submission-success',
            '.application-success'
        ]
        
        for indicator in success_indicators:
            try:
                element = await page.wait_for_selector(indicator, timeout=2000)
                if element:
                    success_text = await element.text_content()
                    return {"success": True, "message": success_text}
            except:
                continue
        
        # Look for error indicators
        error_indicators = [
            '.submission-error',
            '.application-error',
            '[class*="error"]'
        ]
        
        for indicator in error_indicators:
            try:
                element = await page.query_selector(indicator)
                if element:
                    error_text = await element.text_content()
                    return {"success": False, "error": error_text}
            except:
                continue
        
        return {"success": True, "message": "Form submitted"}
        
    except Exception as e:
        return {"success": False, "error": str(e)}

async def _take_screenshot(page, filename_prefix: str) -> Path:
    """Take screenshot and save to file."""
    try:
        filename = file_manager.generate_filename(filename_prefix, "png")
        screenshot_path = file_manager.screenshots_dir / filename
        
        await page.screenshot(path=str(screenshot_path), full_page=True)
        logger.info(f"Screenshot saved: {screenshot_path}")
        
        return screenshot_path
        
    except Exception as e:
        logger.error(f"Error taking screenshot: {e}")
        # Return a dummy path
        return file_manager.screenshots_dir / "error.png"

# Cleanup function
@mcp.tool()
async def cleanup_automation_resources() -> Dict[str, Any]:
    """Clean up automation resources including browser sessions."""
    global browser
    
    try:
        # Close all active sessions
        for session_id in list(_browser_sessions.keys()):
            await close_session(session_id)
        
        # Close browser
        if browser:
            await browser.close()
            browser = None
        
        logger.info("Automation resources cleaned up")
        
        return {"success": True, "message": "All automation resources cleaned up successfully"}
        
    except Exception as e:
        logger.error(f"Error cleaning up automation resources: {e}")
        return {"success": False, "error": str(e)}


def main():
    """Main entry point for the automation agent."""
    logger.info("Starting Form Automation Agent MCP Server...")
    
    try:
        # Run the MCP server
        mcp.run(transport="stdio")
    except KeyboardInterrupt:
        logger.info("Shutting down Automation Agent...")
        # Clean up resources
        asyncio.run(cleanup_automation_resources())
    except Exception as e:
        logger.error(f"Error running Automation Agent: {e}")
        raise


if __name__ == "__main__":
    main()
