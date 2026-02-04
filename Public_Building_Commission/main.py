import os
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

from dotenv import load_dotenv
from matplotlib import dates
from selenium.webdriver.common.by import By
from seleniumbase import SB
from datetime import datetime
import requests
from lxml import html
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
    response=requests.get(base_url,
                          headers={"User-Agent": "Mozilla/5.0"},
        timeout=30)
    
    response.raise_for_status()
    tree=html.fromstring(response.content)
    print(f"the tree is {tree}")
    bids=[]
    table = tree.xpath("//table[contains(@class,'searchandfilter-result')]")
    if not table:
        table = []
    table = table[0]
    items = []

    for tr in table.xpath(".//tr[td]"): # i.e anywhre inside
        tds=tr.xpath("./td")# direct children only
        due_date=tds[0].text_content().strip()
        today = datetime.now().date()

        try:
            date = datetime.strptime(due_date, "%m/%d/%Y").date()
        except ValueError:
            print(f"Skipping invalid date: {due_date}")
            continue

        # --- SKIP expired bids ---
        if date < today:
            continue


        a=tds[1].xpath(".//a")
        if a:
            title=a[0].text_content().strip()
            link=urljoin(base_url,a[0].get("href"))
        else:
            title=tds[1].text_content().strip()
            link=None
        
        bid_type=tds[2].text_content().strip()
        status=tds[3].text_content().strip()

        print(f"title: {title}, due_date: {due_date}, \nlink: {link}, bid_type: {bid_type}, status: {status}")

        bids.append({
            "title": title,
            "status": status,
            "due_date": due_date,
            "url": link,
            "bid_no":None
        })

        print(f'the bids are {bids}')

        for i,bid in enumerate(bids,start=1):
            title = bid["title"]
            status = bid["status"]
            due_date = bid["due_date"]
            url = bid["url"]
            bid_no = bid["bid_no"]
            if not due_date:
                continue

            due_date = parse_date(due_date)
            print(f"Parsed due_date: {due_date}")
            if due_date == "Invalid Date" or check_date(due_date):
                continue
            print(f"title: {title}")
            if bid_no:
                id= bid_no.strip()
            else:
                id = title[:10].strip()
            print(f"id: {id}")

            hash_val = generate_md5_hash(ecgains, id, None)

            if not check_for_duplicate_amr_hash(session, hash_val):
                print(f"[+] Inserting hash {hash_val}...")
                print(f"    ecgains: {ecgains} number: {id} title: {title} due_date: {due_date} url1: {base_url}    description: {title} hash: {hash_val}`")
                time.sleep(100000)

                insert_to_amr_database(
                    session=session,
                    ecgain=ecgains,
                    number=id,
                    title=title,
                    due_date=due_date,
                    broadcast_date=None,
                    hash=hash_val,
                    url1=base_url,
                    url2=url,
                    description=title,
                )

                time.sleep(1)

except Exception as e:
    print(e)
finally:
    session.close()
    engine.dispose()

print(f"[+] End of the script {script_directory}!")
