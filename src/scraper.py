import asyncio
import aiohttp
import logging
import random
import re
from typing import Optional

from bs4 import BeautifulSoup, Tag

from .interfaces import ILawyerScraper, IListingParser, IProfileParser
from .models import Lawyer, LawyerStatus, Address, ListingData

logger = logging.getLogger(__name__)


class HtmlFetcher:
    """
    Class responsible for asynchronously fetching web page content.
    Uses aiohttp for HTTP requests and asyncio.Semaphore for concurrency control.

    Attributes:
        semaphore (asyncio.Semaphore): Limits the number of concurrent requests.
        delay_range (tuple): Range (min, max) of random delay between requests.
        timeout (aiohttp.ClientTimeout): Time limit for an HTTP request.
        headers (dict): HTTP headers to be used in requests.
    """
    def __init__(self, concurrency_limit: int = 10, delay_range: tuple = (0.5, 1.5), timeout: int = 25):
        self.semaphore = asyncio.Semaphore(concurrency_limit)
        self.delay_range = delay_range
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://www.rejestradwokatow.pl/adwokat/wyszukaj",
        }

    async def fetch(self, session: aiohttp.ClientSession, url: str) -> Optional[str]:
        """
        Asynchronously fetches page content from the given URL.
        Controls the concurrent connection limit and adds a random delay.

        Args:
            session (aiohttp.ClientSession): Active HTTP session.
            url (str): URL to fetch.

        Returns:
            Optional[str]: Page content as string or None in case of error/404.
        """
        async with self.semaphore:
            try:
                await asyncio.sleep(random.uniform(*self.delay_range))
                async with session.get(url, headers=self.headers, timeout=self.timeout) as response:
                    if response.status == 404:
                        return None
                    response.raise_for_status()
                    return await response.text()
            except Exception as e:
                logger.error(f"Network error while fetching {url}: {e}")
                return None


class ListingParser(IListingParser):
    """
    Parses the lawyer listing table, extracting complete metadata.
    """

    BASE_URL = "https://www.rejestradwokatow.pl"

    def parse(self, html: str) -> list[ListingData]:
        """
        Parses the HTML content of a listing page to extract lawyer data.

        Args:
            html (str): The HTML content of the listing page.

        Returns:
            list[ListingData]: A list of ListingData objects containing extracted lawyer information.
        """

        soup = BeautifulSoup(html, 'html.parser')
        data = []

        table = soup.find('table', class_='rejestr')

        if not table or not table.find('tbody'):
            return []

        for row in table.find('tbody').find_all('tr'):
            cells = row.find_all('td')

            if len(cells) >= 8:
                try:
                    last_name = cells[1].get_text(strip=True)
                    first_name = cells[2].get_text(strip=True)
                    city = cells[4].get_text(strip=True)
                    bar_assoc = cells[5].get_text(strip=True)
                    status_raw = cells[6].get_text(strip=True)

                    link_tag = cells[7].find('a')
                    url = link_tag['href'].strip()

                    data.append(ListingData(
                        url=url,
                        first_name=first_name,
                        last_name=last_name,
                        city=city,
                        bar_assoc=bar_assoc,
                        status_raw=status_raw
                    ))
                except Exception as e:
                    logger.warning(f"Error parsing row {row}: {e}")
                    continue
        return data


class ProfileParser(IProfileParser):
    """
    Represents a parser for individual lawyer profile pages.
    """

    POSTAL_CODE_PATTERN = re.compile(r'(\d{2}-\d{3})\s+(.*)')
    EMAIL_PATTERN = re.compile(r'[\w\.-]+@[\w\.-]+\.\w+')
    MOBILE_PATTERN = re.compile(r'Komórkowy:\s*([+\d][\d\s-]*)')
    LANDLINE_PATTERN = re.compile(r'Stacjonarny:\s*([+\d][\d\s-]*)')

    def parse_profile(self, html: str, listing_data: ListingData) -> Optional[Lawyer]:
        """
        Parses the HTML content of a profile page and combines it with listing data
        to create a complete Lawyer object.

        Args:
            html (str): The HTML content of the profile page.
            listing_data (ListingData): Data extracted from the listing page.

        Returns:
            Optional[Lawyer]: The parsed Lawyer object, or None if parsing fails.
        """

        try:
            # parse html
            soup = BeautifulSoup(html, 'html.parser')

            # get section with lawyer details
            section = soup.find('section')

            # get raw contact data
            raw_contact_data = []
            container = soup.find('div', class_='special_one')
            if container:
                contact_data_container = container.find('div', class_='line_list_K')
                if contact_data_container:
                    raw_contact_data = contact_data_container.get_text(separator='\n', strip=True).splitlines()

            # parse lawyer details
            license_id = self._extract_license_id(section)
            email = self._extract_email_address(raw_contact_data, section)
            address = self._extract_address(raw_contact_data, listing_data.city)
            phone = self._extract_phone_number(raw_contact_data)
            status = LawyerStatus.from_text(listing_data.status_raw)
            bar_assoc = listing_data.bar_assoc or None

            # create lawyer object
            return Lawyer(
                license_id=license_id,
                first_name=listing_data.first_name,
                last_name=listing_data.last_name,
                status=status,
                email=email,
                address=address,
                phone=phone,
                bar_assoc=bar_assoc
            )

        except Exception as e:
            logger.error(f"Error parsing profile for {listing_data.url}: {e}")
            return None

    def _extract_license_id(self, section: Tag) -> Optional[str]:
        """
        Extracts the license ID from the HTML section.

        Args:
            section (Tag): The HTML content of the section.

        Returns:
            Optional[str]: The license ID or None if not found.
        """
        if section:
            tag = section.find('h3')
            return tag.get_text(strip=True) if tag else None
        return None

    def _extract_address(self, raw_contact_data: list[str], city: str = None) -> Optional[Address]:
        """
        Extracts the address from the raw contact data.

        This method attempts to find a postal code and city in the raw contact data.
        If found, it extracts the street (assumed to be the line before the postal code)
        and constructs an Address object.

        Args:
            raw_contact_data (list[str]): A list of raw text lines containing contact data.

        Returns:
            Optional[Address]: The extracted Address object or None if not found.
        """
        if raw_contact_data:
            # try to get postal code, city and street address
            for i, line in enumerate(raw_contact_data):
                match = self.POSTAL_CODE_PATTERN.match(line)
                if match:
                    city = match.group(2)
                    postal_code = match.group(1)
                    street = raw_contact_data[i - 1] if i > 0 else None
                    full_raw = ' '.join(raw_contact_data) or None

                    # create Address object with extracted data if found
                    return Address(city=city, postal_code=postal_code, street=street, full_raw=full_raw)

        # create Address object with default values if not found
        return Address(city=city, postal_code=None) if city else None

    def _extract_email_address(self, raw_contact_data: list[str], section: Optional[Tag] = None) -> Optional[str]:
        """
        Extracts the email address from the raw contact data or a specific HTML div.

        Args:
            raw_contact_data (list[str]): A list of raw text lines containing contact data.
            section (Optional[Tag]): The HTML section to search for email in a specific div.

        Returns:
            Optional[str]: The extracted email address or None if not found.
        """
        if raw_contact_data:
            text = ' '.join(raw_contact_data)
            email_match = re.search(self.EMAIL_PATTERN, text)
            if email_match:
                return email_match.group(0)
        if section:
            email_div = section.find('div', class_='address_e')
            if email_div and email_div.has_attr('data-ea') and email_div.has_attr('data-eb'):
                return f"{email_div['data-ea']}@{email_div['data-eb']}"
        return None

    def _extract_phone_number(self, raw_contact_data: list[str]) -> Optional[str]:
        """
        Extracts the phone number from the raw contact data.

        Args:
            raw_contact_data (list[str]): A list of raw text lines containing contact data.

        Returns:
            Optional[str]: The extracted phone number or None if not found.
        """
        if raw_contact_data:
            text = ' '.join(raw_contact_data)
            mobile_match = re.search(self.MOBILE_PATTERN, text)

            if mobile_match:
                return mobile_match.group(1)

            landline_match = re.search(self.LANDLINE_PATTERN, text)

            if landline_match:
                return landline_match.group(1)

        return None

class AsyncLawyerScraper(ILawyerScraper):
    """
    Main scraper class for lawyer data.
    It orchestrates fetching listing pages, parsing them for profile URLs,
    and then fetching and parsing individual lawyer profile pages.
    """

    def __init__(self, concurrency_limit: int = 10, delay_range: tuple = (0.5, 1.5), timeout: int = 25):
        self.fetcher = HtmlFetcher(concurrency_limit, delay_range, timeout)
        self.listing_parser = ListingParser()
        self.profile_parser = ProfileParser()

    async def scrape_urls(self, pagination_urls: set[str]) -> list[Lawyer]:
        """
        Scrape lawyer data from a list of pagination URLs.

        Args:
            pagination_urls (set[str]): A set of URLs for the listing pages.

        Returns:
            list[Lawyer]: A list of Lawyer objects containing the scraped data.
        """

        results = []
        queue = asyncio.Queue()

        async with aiohttp.ClientSession() as session:
            # Producer: Fetch the list -> generate queue of profile URLs
            producer = asyncio.create_task(self._producer(session, pagination_urls, queue))

            # Consumers: Process profile URLs from the queue
            consumers = [asyncio.create_task(self._consumer(session, queue, results)) for _ in range(10)]

            # Wait for all tasks to complete
            await producer
            await queue.join()

            for c in consumers:
                c.cancel()

        return results

    async def _producer(self, session: aiohttp.ClientSession, urls: set[str], queue: asyncio.Queue):
        """
        Fetches listing pages and populates the queue with ListingData objects.

        Args:
            session (aiohttp.ClientSession): Active HTTP session.
            urls (set[str]): A set of URLs for the listing pages.
            queue (asyncio.Queue): A queue for storing ListingData objects.
        """
        logger.info("Processing pagination URLs...")

        # Fetch all listing pages concurrently and add to the queue without waiting for results
        async def fetch_and_queue(url):
            logger.info(f"Fetching page: {url}")
            try:
                html = await self.fetcher.fetch(session, url)
                if html:
                    items = self.listing_parser.parse(html)
                    for item in items:
                        queue.put_nowait(item)
                    logger.info(f"Queued {len(items)} items from {url}")
                else:
                    logger.warning(f"Failed to fetch page: {url}")
            except Exception as e:
                logger.error(f"Error fetching {url}: {e}")

        # Create tasks for fetching and queuing, and run them concurrently
        await asyncio.gather(*[fetch_and_queue(url) for url in urls])

        logger.info("Finished processing pagination URLs.")

    async def _consumer(self, session: aiohttp.ClientSession, queue: asyncio.Queue, results: list[Lawyer]):
        """
        Consumes ListingData objects from the queue, fetches profile pages, and parses them.
        Stores the parsed Lawyer objects in the results list.

        Args:
            session (aiohttp.ClientSession): Active HTTP session.
            queue (asyncio.Queue): A queue containing ListingData objects.
            results (list[Lawyer]): A list to store the parsed Lawyer objects.
        """
        while True:
            listing_data = await queue.get()
            try:
                logger.info(f"Processing profile for {listing_data.first_name} {listing_data.last_name}")
                html = await self.fetcher.fetch(session, listing_data.url)
                if html:
                    lawyer = self.profile_parser.parse_profile(html, listing_data)
                    if lawyer:
                        results.append(lawyer)
                        logger.info(f"Processed profile for {listing_data.first_name} {listing_data.last_name}")
                    else:
                        logger.warning(f"Failed to parse profile for {listing_data.first_name} {listing_data.last_name}")
                else:
                    logger.warning(f"Failed to fetch profile for {listing_data.first_name} {listing_data.last_name}")
            except Exception as e:
                logger.error(f"Error processing {listing_data.url}: {e}")
            finally:
                queue.task_done()
