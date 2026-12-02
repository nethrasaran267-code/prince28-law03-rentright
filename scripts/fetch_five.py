import asyncio
from pathlib import Path

from fetch import fetch_all, read_sources

ROOT = Path(__file__).resolve().parent.parent

TARGET_URLS = {
    "https://www.stationeryprinting.tn.gov.in/extraordinary/2024/160_Ex_IV_2_2024.pdf",
    "https://prsindia.org/files/bills_acts/acts_states/tamil-nadu/1955/1955TN14.pdf",
    "https://tnhb.tn.gov.in/assets/documents/Act%20%26%20Rules/ActNo44of2022TamilNadu.pdf",
    "https://www.stationeryprinting.tn.gov.in/extraordinary/2024/303_Ex_III_1a_2024.pdf",
    "https://www.stationeryprinting.tn.gov.in/extraordinary/2022/326_Ex_II_2.pdf",
}


async def main():
    sources = read_sources(ROOT / "data" / "sources.csv")
    selected = [src for src in sources if src.url in TARGET_URLS]

    if len(selected) != len(TARGET_URLS):
        raise SystemExit(f"Expected 5 unique URLs, found {len(selected)}. Check data/sources.csv.")

    print(f"Selected {len(selected)} documents:")
    for src in selected:
        print(f" - {src.title}")

    counts = await fetch_all(selected, root=ROOT)
    print("\nDownload results:")
    for status, count in counts.items():
        print(f"{status}: {count}")


if __name__ == "__main__":
    asyncio.run(main())
