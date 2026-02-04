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
    bid=[]
    bids=[]
    tables = tree.xpath("//table[contains(@class,'table') and contains(@class,'table-bordered')]")
    h5 = tree.xpath("//h5[.//text()[contains(., 'Current Bids')]]")
    if not h5:
        print("No 'Current Bids' section found.")
        h5 = []

    # Collect all <a> after that h5 (up to you how strict you want to be)
    links = h5[0].xpath(".//following::a[contains(@href, '.pdf')][position() <= 10]")
    bid = [(a.text_content().strip(), a.get("href")) for a in links if a.text_content().strip()]
    for title ,url in bid:
        bids.append({
            "title": title,
            "url": url,
            "status":"NA",
            "due_date":None,
            "bid_no":None
        })
    print(f"the bids are {bids}")    


    for i,bid in enumerate(bids,start=1):

        title = bid["title"]
        status = bid["status"]
        due_date = bid["due_date"]
        url = bid["url"]
        bid_no = bid["bid_no"]


        print(f"title: {title}")
        if bid_no:
            id= bid_no.strip()
        else:
            id = title[:10].strip()
        print(f"id: {id}")
        print(f"bid_no is {bid_no}")
        hash_val = generate_md5_hash(ecgains, id, None)
        print(f"Generated hash: {hash_val} ")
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
