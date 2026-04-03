import requests
from bs4 import BeautifulSoup
from tqdm import tqdm
import time
import pandas as pd
from collections import Counter

BASE_LIST_URL = "https://research.lancaster-university.uk/en/equipments/high-end-computing-cluster-hec/publications/?page="
HEADERS = {"User-Agent": "Chrome"}

# Step 1: collect publication URLs
publication_links = []

for page in range(29):   # amount of pages
    url = BASE_LIST_URL + str(page)
    r = requests.get(url, headers=HEADERS)
    soup = BeautifulSoup(r.text, "html.parser")

    pubs = soup.select("h3.title a")

    for p in pubs:
        link = p["href"]
        publication_links.append(link)

print("Total publications found:", len(publication_links))

# Step 2: extract DOI
def get_doi(pub_url):
    try:
        r = requests.get(pub_url, headers=HEADERS)
        soup = BeautifulSoup(r.text, "html.parser")

        doi_link = soup.find("a", href=lambda x: x and "doi.org" in x)

        if doi_link:
            doi = doi_link["href"].split("doi.org/")[-1]
            return doi
    except:
        pass

    return None

# Step 3: query OpenAlex
def get_openalex_data(doi):
    try:
        url = f"https://api.openalex.org/works/https://doi.org/{doi}"
        r = requests.get(url)
        data = r.json()

        citations = data.get("cited_by_count", 0)
        fwci = data.get("fwci", None)
        year = data.get("publication_year", None)

        percentile = None
        if data.get("citation_normalized_percentile"):
            percentile = data["citation_normalized_percentile"]["value"]

        subfield = None
        if data.get("primary_topic"):
            subfield = data["primary_topic"]["subfield"]["display_name"]

        return citations, fwci, percentile, subfield, year

    except:
        return 0, None, None, None, None

# Step 4: iterate and collect metrics
records = []
citations_list = []
fwci_list = []
percentile_list = []
subfields = []

missing_doi = 0
paper_number = 1

for pub in tqdm(publication_links):
    doi = get_doi(pub)

    if doi:
        citations, fwci, percentile, subfield, year = get_openalex_data(doi)

        # exclude recent papers
        if year and year <= 2023:
            records.append({
                "Paper Number": paper_number,
                "Subfield": subfield,
                "Citations": citations,
                "FWCI": fwci,
                "Citation Percentile": percentile*100 if percentile else None
            })

            citations_list.append(citations)

            if fwci is not None:
                fwci_list.append(fwci)
            if percentile is not None:
                percentile_list.append(percentile)
            if subfield:
                subfields.append(subfield)

            paper_number += 1
    else:
        missing_doi += 1

    time.sleep(0.1)

# Step 5: compute metrics
total_citations = sum(citations_list)
average_citations = total_citations / len(citations_list) if citations_list else 0
average_fwci = sum(fwci_list) / len(fwci_list) if fwci_list else 0
average_percentile = (sum(percentile_list) / len(percentile_list)) * 100 if percentile_list else 0

print("\nTotal citations:", total_citations)
print("Average citations:", average_citations)
print("Average FWCI:", average_fwci)
print("Average citation percentile:", average_percentile)
print("Publications without DOI:", missing_doi)
print("Publications with citations:", len(citations_list))
print("Publications with FWCI:", len(fwci_list))
print("Publications with percentile:", len(percentile_list))

# Step 6: create subfield spreadsheet
subfield_counts = Counter(subfields)

df = pd.DataFrame(
    subfield_counts.items(),
    columns=["Subfield", "Paper Count"]
).sort_values("Paper Count", ascending=False)

df.to_excel("subfields.xlsx", index=False)

print("\nExcel file saved: subfields.xlsx")

# Step 7: save full paper-level data to Excel

df = pd.DataFrame(records)
df.to_excel("hec_bibliometrics.xlsx", index=False)

print("\nExcel file saved: hec_bibliometrics.xlsx")
