"""
Playwright-based Web Scraper for Screener.in
Lightweight alternative to Selenium for AWS Lambda deployment.

Usage:
    from WebScraperPlaywright import scrape_screener_company
    company_folder, tables_saved = scrape_screener_company("RELIANCE")
"""

import os
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from dotenv import load_dotenv

load_dotenv(override=True)


def clean_filename(name: str) -> str:
    """Clean string to be used as filename."""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', '_', name)
    return name[:50]


def transform_financial_table(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """
    Transform scraped table: flip rows/columns, add ticker, clean column names.
    """
    if df.empty:
        return df

    # Check if first column contains row labels (typical Screener format)
    first_col = df.columns[0]
    if df[first_col].dtype == object:
        # Flip: first column becomes new column headers
        df = df.set_index(first_col).T.reset_index()
        df.rename(columns={'index': 'Financial_Year'}, inplace=True)

    # Add ticker
    df.insert(0, 'Company_Ticker', ticker.upper())

    # Clean column names
    df.columns = [
        re.sub(r'\s+', '_', str(c).strip()).replace('.', '_')
        for c in df.columns
    ]

    return df


def login_to_screener(page) -> bool:
    """Login to Screener.in using credentials from environment."""
    email = os.getenv("SCRUSER")
    password = os.getenv("SCRPASSWORD")

    if not email or not password:
        print("⚠️  SCRUSER/SCRPASSWORD not set in .env")
        return False

    try:
        print("🔐 Logging into Screener.in...")
        page.goto("https://www.screener.in/login/", wait_until="networkidle", timeout=30000)

        # Fill login form
        page.fill('input[name="username"]', email)
        page.fill('input[name="password"]', password)
        page.click('button[type="submit"]')

        # Wait for redirect (successful login redirects away from /login/)
        page.wait_for_timeout(3000)

        if "/login/" not in page.url:
            print("✅ Login successful")
            return True
        else:
            print("❌ Login failed - still on login page")
            return False

    except Exception as e:
        print(f"❌ Login error: {e}")
        return False


def expand_all_accordions(page):
    """Click all plus symbols and expand all accordion sections - ENHANCED VERSION.
    
    Ported from WebScraper.py (Selenium) to Playwright.
    Includes safety checks to avoid crashing the browser.
    """
    print("  Expanding all accordion sections...")
    
    def is_page_open():
        """Check if the page is still accessible."""
        try:
            page.evaluate("1")
            return True
        except:
            return False
    
    # Wait for page to settle
    page.wait_for_timeout(1000)
    
    # Strategy 1: Repeatedly scan for expand/plus elements while scrolling the page
    print("    Looking for expand buttons with repeated passes...")
    
    # More selective selectors - avoid broad patterns that may click links
    expand_selectors = [
        "button.button-plain",
        "span.icon-plus",
        "i.icon-plus",
        "button[title*='expand' i]",
        "button[aria-expanded='false']",
        "button.accordion-button.collapsed",
        "[data-toggle='collapse']",
    ]
    
    total_clicked = 0
    
    try:
        page_height = page.evaluate("document.body.scrollHeight || 0") or 0
    except Exception:
        page_height = 0
    
    # Do a few passes from top to bottom
    max_passes = 2  # Reduced from 3 to be faster
    for pass_num in range(max_passes):
        if not is_page_open():
            print("    ⚠️ Page closed, stopping expansion")
            return
            
        print(f"      Pass {pass_num + 1}/{max_passes} for expand buttons...")
        
        # Scroll in steps to ensure lazy content loads
        if page_height > 0:
            steps = min(10, page_height // 500)  # Fewer scroll steps
            for i in range(steps + 1):
                y = int(page_height * i / max(steps, 1))
                try:
                    page.evaluate(f"window.scrollTo(0, {y})")
                    page.wait_for_timeout(200)
                except Exception:
                    break
        
        for selector in expand_selectors:
            if not is_page_open():
                return
            try:
                elements = page.query_selector_all(selector)
            except Exception:
                continue
            
            for elem in elements:
                if not is_page_open():
                    return
                try:
                    if not elem.is_visible():
                        continue
                    
                    # Skip if aria-expanded already true
                    aria = (elem.get_attribute('aria-expanded') or '').lower()
                    if aria == 'true':
                        continue
                    
                    # Skip links that might navigate away
                    tag_name = elem.evaluate("el => el.tagName.toLowerCase()")
                    if tag_name == 'a':
                        href = elem.get_attribute('href') or ''
                        if href and not href.startswith('#') and not href.startswith('javascript:'):
                            continue
                    
                    elem.scroll_into_view_if_needed()
                    page.wait_for_timeout(100)
                    
                    try:
                        elem.click()
                        total_clicked += 1
                    except Exception:
                        pass
                    
                    page.wait_for_timeout(150)
                except Exception:
                    continue
    
    print(f"    Clicked {total_clicked} expand buttons")
    
    if not is_page_open():
        return
    
    # Strategy 2: Execute JavaScript to show hidden content (NO clicking - just CSS changes)
    print("    Executing JavaScript to show hidden content...")
    
    js_expand = """
    () => {
        var shown = 0;
        
        // Show all table rows that are hidden
        document.querySelectorAll('tr').forEach(function(row) {
            if (row.style.display === 'none') {
                row.style.display = 'table-row';
                row.style.visibility = 'visible';
                shown++;
            }
            row.classList.remove('collapsed');
            row.classList.remove('hidden');
        });
        
        // Show all elements with 'sub' class (Screener.in pattern for nested rows)
        document.querySelectorAll('.sub').forEach(function(el) {
            el.style.display = 'table-row';
            el.style.visibility = 'visible';
            shown++;
        });
        
        // Expand all collapse elements
        document.querySelectorAll('.collapse').forEach(function(el) {
            el.classList.add('show');
            el.style.display = 'block';
            shown++;
        });
        
        return shown;
    }
    """
    
    try:
        shown_count = page.evaluate(js_expand)
        print(f"    JavaScript revealed {shown_count} hidden elements")
    except Exception as e:
        print(f"    JavaScript error: {e}")
        return
    
    if not is_page_open():
        return
        
    page.wait_for_timeout(1000)
    
    # Strategy 3: Click expandable rows with data-key (Screener.in specific)
    print("    Clicking expandable table rows...")
    
    parent_clicked = 0
    try:
        # Only target rows with data-key attribute (safe Screener.in pattern)
        rows = page.query_selector_all("tr[data-key]")
        for row in rows:
            if not is_page_open():
                break
            try:
                if row.is_visible():
                    row.click()
                    parent_clicked += 1
                    page.wait_for_timeout(50)
            except:
                pass
    except Exception as e:
        print(f"    Error clicking rows: {e}")
    
    print(f"    Clicked {parent_clicked} expandable rows")
    
    # Count visible rows
    if is_page_open():
        try:
            total_rows = len(page.query_selector_all("tr"))
            print(f"    Total table rows found: {total_rows}")
        except:
            pass
    
    print("  ✓ Expansion complete")


def click_show_more_buttons(page):
    """Click all 'show more' buttons to reveal hidden content."""
    print("  Clicking 'show more' buttons...")
    clicks = 0
    max_attempts = 5
    
    for attempt in range(max_attempts):
        try:
            # Find buttons/links containing "show more" or "show all" text
            show_more_xpaths = [
                "//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'show more')]",
                "//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'show all')]",
            ]
            
            buttons_found = False
            for xpath in show_more_xpaths:
                try:
                    buttons = page.query_selector_all(f"xpath={xpath}")
                    for btn in buttons:
                        try:
                            if btn.is_visible() and btn.is_enabled():
                                btn.scroll_into_view_if_needed()
                                page.wait_for_timeout(500)
                                btn.click()
                                clicks += 1
                                buttons_found = True
                                page.wait_for_timeout(1000)
                        except:
                            pass
                except:
                    pass
            
            if not buttons_found:
                break
                
        except:
            break
    
    print(f"  Clicked {clicks} 'show more' buttons")
    return clicks


def extract_section_heading(element):
    """Extract the section heading before a table."""
    for _ in range(10):
        prev = element.find_previous(['h2', 'h3', 'h4', 'h5'])
        if prev:
            text = prev.get_text(strip=True)
            if text and len(text) < 50:
                return text
        element = element.parent
        if not element:
            break
    return None


def scrape_screener_company(symbol: str):
    """
    Scrape company data from Screener.in using Playwright.
    
    Args:
        symbol: Stock ticker symbol (e.g., "RELIANCE", "TCS")
        
    Returns:
        Tuple of (company_folder_path, dict_of_saved_tables)
    """
    url = f"https://www.screener.in/company/{symbol}/consolidated/"
    
    # Detect Lambda environment - use /tmp (only writable location in Lambda)
    is_lambda = os.environ.get("LAMBDA_SCRAPER") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    
    if is_lambda:
        company_folder = Path("/tmp/webscraped_Data") / symbol.upper()
    else:
        company_folder = Path(__file__).parent / "webscraped_Data" / symbol.upper()
    
    company_folder.mkdir(parents=True, exist_ok=True)
    
    tables_saved = {}
    
    with sync_playwright() as p:
        # Launch browser - headless for Lambda
        browser_args = [
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-gpu',
            '--single-process',
            '--disable-setuid-sandbox',
        ]
        
        browser = p.chromium.launch(
            headless=True,
            args=browser_args
        )
        
        context = browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
        )
        
        page = context.new_page()
        
        try:
            # Login first
            login_success = login_to_screener(page)
            if not login_success:
                print("⚠️  Continuing without login - data may be limited\n")
            
            print(f"\n{'='*70}")
            print(f"SCRAPING: {symbol}")
            print(f"{'='*70}\n")
            print(f"URL: {url}\n")
            
            # Navigate to company page
            page.goto(url, wait_until="networkidle", timeout=30000)
            print("✓ Page loaded\n")
            
            # Scroll to load lazy content
            print("Scrolling to load content...")
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(1000)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(1000)
            
            # Expand accordions and click show more
            expand_all_accordions(page)
            click_show_more_buttons(page)
            
            # Get page content
            html = page.content()
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract company name
            company_name_el = soup.find('h1')
            company_name = company_name_el.text.strip() if company_name_el else symbol
            print(f"Company: {company_name}\n")
            
            # Save HTML
            with open(company_folder / 'full_page.html', 'w', encoding='utf-8') as f:
                f.write(html)
            print(f"✓ Saved: full_page.html\n")
            
            # Extract tables
            print("Extracting financial tables...")
            print("-" * 70)
            
            all_tables = soup.find_all('table')
            
            for idx, table in enumerate(all_tables):
                try:
                    section = extract_section_heading(table)
                    df = pd.read_html(str(table))[0]
                    
                    if df.shape[0] < 2 or df.shape[1] < 2:
                        continue
                    
                    # Determine table name
                    if section:
                        base_name = clean_filename(section)
                    else:
                        first_col_text = ' '.join(df.iloc[:, 0].astype(str).tolist()[:5]).lower()
                        
                        if any(k in first_col_text for k in ['sales', 'revenue', 'operating profit', 'expenses']):
                            base_name = "Profit_Loss"
                        elif any(k in first_col_text for k in ['equity', 'reserves', 'assets', 'liabilities', 'borrowings']):
                            base_name = "Balance_Sheet"
                        elif any(k in first_col_text for k in ['cash from operating', 'cash from investing', 'cash from financing']):
                            base_name = "Cash_Flows"
                        elif any(k in first_col_text for k in ['debtor days', 'roce', 'roe', 'working capital']):
                            base_name = "Ratios"
                        elif 'sep' in first_col_text or 'dec' in first_col_text or 'jun' in first_col_text:
                            base_name = "Quarterly_Results"
                        elif 'promoter' in first_col_text or 'fii' in first_col_text or 'dii' in first_col_text:
                            base_name = "Shareholding_Pattern"
                        else:
                            base_name = f"Table_{idx}"
                    
                    # Handle duplicates
                    name = base_name
                    counter = 1
                    while name in tables_saved:
                        name = f"{base_name}_{counter}"
                        counter += 1
                    
                    # STRICT FILTERING: Only Core Financial Statements
                    clean_name = name.lower().replace(" ", "_")
                    if not any(x in clean_name for x in ["profit", "loss", "balance", "sheet", "cash", "flow"]):
                        continue
                    
                    # Exclude Quarterly/Ratios/Shareholding
                    if any(x in clean_name for x in ["quarterly", "ratio", "shareholding"]):
                        continue
                    
                    # Transform table
                    try:
                        df = transform_financial_table(df, symbol)
                    except Exception as e:
                        print(f"    ! Transformation failed for {name}: {e}")
                    
                    # Save
                    filepath = company_folder / f"{name}.csv"
                    df.to_csv(filepath, index=False)
                    tables_saved[name] = df.shape
                    
                    print(f"  ✓ {name:40} ({df.shape[0]:3} rows × {df.shape[1]:2} cols)")
                    
                except Exception as e:
                    print(f"  ✗ Table {idx}: {e}")
            
            print(f"\n{'='*70}")
            print(f"Tables extracted: {len(tables_saved)}")
            print(f"{'='*70}\n")
            
        except PlaywrightTimeout as e:
            print(f"❌ Timeout error: {e}")
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            browser.close()
    
    return company_folder, tables_saved


# CLI entry point
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python WebScraperPlaywright.py <TICKER>")
        print("Example: python WebScraperPlaywright.py RELIANCE")
        sys.exit(1)
    
    ticker = sys.argv[1].upper()
    folder, tables = scrape_screener_company(ticker)
    
    print(f"\n📁 Output folder: {folder}")
    print(f"📊 Tables saved: {list(tables.keys())}")
