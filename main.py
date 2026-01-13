import asyncio
import logging
import time
import sys

from src.scraper import AsyncLawyerScraper
from src.repository import CsvLawyerRepository

# Configuration
START_PAGE = 1  # the first pagination page to scrape
END_PAGE = 3  # the last pagination page to scrape
CONCURRENCY_LIMIT = 5  # limit of concurrent requests
REQUEST_DELAY_RANGE = (0.5, 1.5)  # random delay between requests (min, max) in seconds
TIMEOUT = 25  # timeout for each request in seconds
OUTPUT_FILENAME = "wyniki_adwokaci.csv"

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s.%(msecs)03d [%(levelname)s] %(message)s",
    datefmt='%H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


async def main():
    # Generate pagination URLs list
    if START_PAGE > END_PAGE:
        logger.error("START_PAGE cannot be greater than END_PAGE.")
        return

    base_url = "https://www.rejestradwokatow.pl/adwokat/wyszukaj/strona/{}"
    urls = {base_url.format(i) for i in range(START_PAGE, END_PAGE + 1)}

    # Initiate scraper and repository objects
    scraper = AsyncLawyerScraper(CONCURRENCY_LIMIT, REQUEST_DELAY_RANGE, TIMEOUT)
    repository = CsvLawyerRepository(filename=OUTPUT_FILENAME)

    # Starting scraping process
    start_time = time.time()

    logger.info(f"Start scraping process for pages {START_PAGE} to {END_PAGE}.")

    try:
        logger.info("Downloading pagination pages...")
        results = await scraper.scrape_urls(urls)

        duration = time.time() - start_time
        logger.info(f"Scrapping process finished in {duration:.2f} seconds.")
        logger.info(f"Number of results: {len(results)}")

        # Saving data to CSV file
        if results:
            logger.info(f"Saving data to {repository.output_file}...")
            await repository.save_all(results)
            logger.info("Data saved successfully.")
        else:
            logger.warning("No data to save.")

    except Exception as e:
        logger.critical(f"Error during scraping process: {e}", exc_info=True)


if __name__ == "__main__":
    if sys.platform.startswith('win'):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Process interrupted by user.")