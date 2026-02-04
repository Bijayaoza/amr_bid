import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from matplotlib import dates
from selenium.webdriver.common.by import By
from seleniumbase import SB
from datetime import datetime

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..\\..")))
# sys.path.append(os.getcwd())
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # <-- /.../kishan/scripts
sys.path.insert(0, str(PROJECT_ROOT))


print(f"PROJECT_ROOT: {PROJECT_ROOT}")

from utils import (
    check_date,
    check_for_duplicate_amr_hash,
    create_database_session,
    generate_md5_hash,
    insert_to_amr_database,
    parse_date,
)

script_directory = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.join(script_directory, ".env")
load_dotenv(env_path)

ecgains = os.getenv("ECGAINS")
base_url = os.getenv("MAIN_URL")
smi_data_url = os.getenv("SMI_DATA_URL")

session, engine = create_database_session(smi_data_url)

try:
    with SB(uc=True, headless=False, locale_code="en") as sb:
        sb.get(base_url)

        time.sleep(10)
        # iframes = sb.find_elements("iframe")
        # print("iframes:", len(iframes))

        sb.click("div.column div.accordion-panel  > h2.panel-heading .panel-toggle-icon")
        # sb.click(f"div.accordion-panel:nth-match({1}) > h2.panel-heading > button.panel-heading-button")
        # buttons = sb.find_elements("h2.panel-heading > button.panel-heading-button")
        # print("buttons:", len(buttons))



        # Click accordion
        # sb.click("div.column div.accordion-panel > h2.panel-heading .panel-toggle-icon")

        # Wait for the panel body to load
        sb.wait_for_element_visible("div.accordion-panel-active-wrapper", timeout=10)

        # Get the OPEN panel container
        panel = sb.find_element("div.accordion-panel-active-wrapper")

        # 🔽 Scroll the panel into view (not the page)
        sb.execute_script("arguments[0].scrollIntoView({block:'center'});", panel)

        # 🔽 ALSO scroll the inner container to bottom (Vue lazy render safety)
        scroll_box = sb.find_element("div.draggable-node-list-container")
        sb.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", scroll_box)

        # Now extract bids
        bid_ps = panel.find_elements(
            "xpath",
            ".//div[contains(@class,'html-wrapper')]//p[.//strong[contains(., 'Bid No')]]"
        )

        print("Bid count:", len(bid_ps))
        for i, p in enumerate(bid_ps, 1):
            print(f"{i}. {p.text.strip()}")
        
        # get the wrapper (ONE element)
        wrapper = panel.find_element("css selector", "div.html-wrapper")
        ps = wrapper.find_elements("css selector", "p")

        print("Total p tags:", len(ps))


        time.sleep(5)


        bid_data = []   # ← THIS is your stored variable
        current = None

        for p in ps:
            text = p.text.strip()
            if not text:
                continue

            # BID LINE
            if text.startswith("Bid No"):
                parts = text.split()
                bid_no = parts[2]
                bid_name = " ".join(parts[3:])

                current = {
                    "bid_no": bid_no,
                    "bid_name": bid_name,
                    "date": ""
                }
                bid_data.append(current)

            # DATE LINE
            elif "@" in text and current and current["date"] == "":
                raw_date = text.split("@")[0].strip()
                dt = datetime.strptime(raw_date, "%B %d, %Y")
                current["date"] = dt.strftime("%-d/%-m/%Y")

        # 🔥 Now everything is stored
        print(f"bid_data: {bid_data}")

        for bid_idx, bid_element in enumerate(bid_data):

            due_date = bid_element.get("date", "").strip()
            print(f"Processing bid {bid_idx + 1}: due_date = {due_date}")
            if not due_date:
                continue

            due_date = parse_date(due_date)
            if due_date == "Invalid Date" or check_date(due_date):
                continue

            # Build title same way as other scrapers
            title = f"{bid_element.get('bid_name', '')}".strip()
            print(f"    title: {title}")
            if bid_element.get('bid_no', ''):
                id= bid_element.get('bid_no', '')
            else:
                id = title[:10].strip()


            hash_val = generate_md5_hash(ecgains, id, None)

            if not check_for_duplicate_amr_hash(session, hash_val):
                print(f"[+] Inserting hash {hash_val}...")
                print(f"    ecgains: {ecgains} number: {id} title: {title} due_date: {due_date} url1: {base_url}    description: {title} hash: {hash_val}`")
                insert_to_amr_database(
                    session=session,
                    ecgain=ecgains,
                    number=id,
                    title=title,
                    due_date=due_date,
                    broadcast_date=None,
                    hash=hash_val,
                    url1=base_url,
                    url2=None,
                    description=title,
                )

                time.sleep(1)

                time.sleep(1)
except Exception as e:
    print(e)
finally:
    session.close()
    engine.dispose()

print(f"[+] End of the script {script_directory}!")
