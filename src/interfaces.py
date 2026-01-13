from abc import ABC, abstractmethod
from typing import Optional
from pathlib import Path

from .models import Lawyer, ListingData


class ILawyerRepository(ABC):
    """
    An interface for a repository for storing and retrieving lawyer data.
    """

    @abstractmethod
    async def save(self, lawyer: Lawyer) -> None:
        """
        Save a single lawyer object.

        Args:
            lawyer (Lawyer): The Lawyer object to save.
        """
        pass

    @abstractmethod
    async def save_all(self, lawyers: list[Lawyer]) -> None:
        """
        Save a list of lawyer objects.

        Args:
            lawyers (list[Lawyer]): A list of Lawyer objects to save.
        """
        pass

    @abstractmethod
    async def get_all(self, filepath: str | Path) -> list[Lawyer]:
        """
        Retrieve all lawyer objects from the repository.

        Args:
            filepath (str | Path): The path to the file from which to retrieve lawyer data.

        Returns:
            list[Lawyer]: A list of Lawyer objects.
        """
        pass


class ILawyerScraper(ABC):
    """
    An interface for a lawyer data scraper.
    """

    @abstractmethod
    async def scrape_urls(self, urls: list[str]) -> list[Lawyer]:
        """
        Scrape lawyer data from a list of URLs.

        Args:
            urls (list[str]): A list of URLs to scrape.

        Returns:
            list[Lawyer]: A list of Lawyer objects containing the scraped data.
        """
        pass

class IListingParser(ABC):
    """
    Interface for parsing lawyer listing pages.
    """
    @abstractmethod
    def parse(self, html: str) -> list:
        """
        Parses the HTML content of a listing page.

        Args:
            html (str): The HTML content of the page.

        Returns:
            list: A list of extracted data objects (e.g., ListingData).
        """
        pass

class IProfileParser(ABC):
    """
    Interface for parsing lawyer profile pages.
    """
    @abstractmethod
    def parse_profile(self, html: str, listing_data: ListingData) -> Optional[Lawyer]:
        """
        Parses the HTML content of a profile page.

        Args:
            html (str): The HTML content of the profile page.
            listing_data (ListingData): Data extracted from the listing page.

        Returns:
            Optional[Lawyer]: The parsed Lawyer object, or None if parsing fails.
        """
        pass
