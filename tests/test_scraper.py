import pytest
import aiohttp
import asyncio
from bs4 import BeautifulSoup

from unittest.mock import AsyncMock, MagicMock

from src.models import Lawyer, LawyerStatus, Address, ListingData
from src.scraper import HtmlFetcher, ListingParser, ProfileParser, AsyncLawyerScraper


@pytest.fixture
def mock_session():
    """Fixture for a mock aiohttp client session."""
    return AsyncMock(spec=aiohttp.ClientSession)


@pytest.fixture
def html_fetcher():
    """Fixture for an HtmlFetcher instance."""
    return HtmlFetcher(concurrency_limit=1, delay_range=(0, 0))


@pytest.fixture
def listing_parser():
    """Fixture for a ListingParser instance."""
    return ListingParser()


@pytest.fixture
def profile_parser():
    """Fixture for a ProfileParser instance."""
    return ProfileParser()


@pytest.fixture
def sample_listing_html():
    """Fixture for sample HTML content of a listing page."""
    return """
    <html><body>
        <table class="rejestr">
            <tbody>
                <tr>
                    <td>1</td>
                    <td>Kowalski</td>
                    <td>Jan</td>
                    <td></td>
                    <td>Warszawa</td>
                    <td>Okręgowa Rada Adwokacka w Warszawie</td>
                    <td>Wykonujący zawód</td>
                    <td><a href="https://example.org/adwokat/1">Szczegóły</a></td>
                </tr>
                <tr>
                    <td>2</td>
                    <td>Nowak</td>
                    <td>Anna</td>
                    <td></td>
                    <td>Kraków</td>
                    <td>Okręgowa Rada Adwokacka w Krakowie</td>
                    <td>Niewykonujący zawodu</td>
                    <td><a href="https://example.org/adwokat/2">Szczegóły</a></td>
                </tr>
            </tbody>
        </table>
    </body></html>
    """


@pytest.fixture
def sample_profile_html():
    """Fixture for sample HTML content of a profile page."""
    return """
    <html><body>
        <section>
            <h3>WA-1234</h3>
            <div class="special_one">
                <div class="line_list_K">
                    ul. Testowa 1<br/>
                    00-001 Warszawa<br/>
                    Telefon: Stacjonarny: 2212345<br/>
                    Komórkowy: 500123456<br/>
                    E-mail: jan.kowalski@example.com
                </div>
            </div>
            <div class="address_e" data-ea="test" data-eb="example.com"></div>
        </section>
    </body></html>
    """


@pytest.mark.asyncio
class TestHtmlFetcher:
    async def test_fetch_success(self, mock_session, html_fetcher):
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.raise_for_status.return_value = None
        mock_response.text.return_value = "<html>test</html>"
        mock_session.get.return_value.__aenter__.return_value = mock_response

        content = await html_fetcher.fetch(mock_session, "http://example.com")
        assert content == "<html>test</html>"
        mock_session.get.assert_called_once_with(
            "http://example.com", headers=html_fetcher.headers, timeout=html_fetcher.timeout
        )

    async def test_fetch_404(self, mock_session, html_fetcher):
        mock_response = AsyncMock()
        mock_response.status = 404
        mock_session.get.return_value.__aenter__.return_value = mock_response

        content = await html_fetcher.fetch(mock_session, "http://example.com/404")
        assert content is None

    async def test_fetch_network_error(self, mock_session, html_fetcher):
        mock_session.get.side_effect = aiohttp.ClientError("Connection refused")

        content = await html_fetcher.fetch(mock_session, "http://example.com/error")
        assert content is None


class TestListingParser:
    def test_parse_success(self, listing_parser, sample_listing_html):
        listings = listing_parser.parse(sample_listing_html)

        assert len(listings) == 2
        assert listings[0].last_name == "Kowalski"
        assert listings[0].first_name == "Jan"
        assert listings[0].city == "Warszawa"
        assert listings[0].bar_assoc == "Okręgowa Rada Adwokacka w Warszawie"
        assert listings[0].status_raw == "Wykonujący zawód"
        assert listings[0].url == "https://example.org/adwokat/1"
        assert listings[1].last_name == "Nowak"
        assert listings[1].first_name == "Anna"
        assert listings[1].city == "Kraków"
        assert listings[1].bar_assoc == "Okręgowa Rada Adwokacka w Krakowie"
        assert listings[1].status_raw == "Niewykonujący zawodu"
        assert listings[1].url == "https://example.org/adwokat/2"

    def test_parse_empty_table(self, listing_parser):
        html = "<html><body><table class='rejestr'><tbody></tbody></table></body></html>"
        listings = listing_parser.parse(html)
        assert len(listings) == 0

    def test_parse_no_table(self, listing_parser):
        html = "<html><body><p>No table here</p></body></html>"
        listings = listing_parser.parse(html)
        assert len(listings) == 0


class TestProfileParser:
    @pytest.fixture
    def sample_listing_data(self):
        return ListingData(
            url="https://example.org/adwokat/1",
            first_name="Jan",
            last_name="Kowalski",
            city="Warszawa",
            bar_assoc="Warszawa",
            status_raw="Wykonujący zawód"
        )

    def test_parse_profile_success(self, profile_parser, sample_profile_html, sample_listing_data):
        lawyer = profile_parser.parse_profile(sample_profile_html, sample_listing_data)

        assert lawyer is not None
        assert lawyer.license_id == "WA-1234"
        assert lawyer.first_name == "Jan"
        assert lawyer.last_name == "Kowalski"
        assert lawyer.status == LawyerStatus.ACTIVE
        assert lawyer.email == "jan.kowalski@example.com"
        assert lawyer.phone == "500123456"
        assert lawyer.address.street == "Testowa 1"
        assert lawyer.address.postal_code == "00-001"
        assert lawyer.address.city == "Warszawa"

    def test_extract_license_id(self, profile_parser, sample_profile_html):
        soup = BeautifulSoup(sample_profile_html, 'html.parser')
        section = soup.find('section')
        license_id = profile_parser._extract_license_id(section)
        assert license_id == "WA-1234"

    def test_extract_address(self, profile_parser):
        raw_contact_data = [
            "Testowa 1",
            "00-001 Warszawa",
            "Telefon: Stacjonarny: 2212345"
        ]
        address = profile_parser._extract_address(raw_contact_data, city="Warszawa")
        assert address.street == "Testowa 1"
        assert address.postal_code == "00-001"
        assert address.city == "Warszawa"

    def test_extract_email_address_from_raw_data(self, profile_parser):
        raw_contact_data = ["E-mail: jan.kowalski@example.com"]
        email = profile_parser._extract_email_address(raw_contact_data)
        assert email == "jan.kowalski@example.com"

    def test_extract_email_address_from_div(self, profile_parser, sample_profile_html):
        soup = BeautifulSoup(sample_profile_html, 'html.parser')
        section = soup.find('section')
        email = profile_parser._extract_email_address([], section)
        assert email == "test@example.com"

    def test_extract_phone_number_mobile(self, profile_parser):
        raw_contact_data = ["Komórkowy: 500-123-456"]
        phone = profile_parser._extract_phone_number(raw_contact_data)
        assert phone == "500-123-456"

    def test_extract_phone_number_landline(self, profile_parser):
        raw_contact_data = ["Stacjonarny: 22 123 45 67"]
        phone = profile_parser._extract_phone_number(raw_contact_data)
        assert phone == "22 123 45 67"

    def test_parse_profile_no_contact_data(self, profile_parser, sample_listing_data):
        html = """
        <html><body>
            <section>
                <h3>WA-1234</h3>
            </section>
        </body></html>
        """
        lawyer = profile_parser.parse_profile(html, sample_listing_data)
        assert lawyer is not None
        assert lawyer.email is None
        assert lawyer.phone is None
        assert lawyer.address.city == "Warszawa"
        assert lawyer.address.street is None
        assert lawyer.address.postal_code is None
        assert lawyer.address.full_raw is None
        assert lawyer.bar_assoc == "Warszawa"


class TestAsyncLawyerScraper:
    @pytest.fixture
    def mock_scraper(self, mocker):
        """Fixture for a mock AsyncLawyerScraper instance."""
        mocker.patch('src.scraper.HtmlFetcher', autospec=True)
        mocker.patch('src.scraper.ListingParser', autospec=True)
        mocker.patch('src.scraper.ProfileParser', autospec=True)
        scraper = AsyncLawyerScraper()
        scraper.fetcher.fetch = AsyncMock(return_value="<html>...</html>")
        return scraper

    @pytest.fixture
    def sample_listing_data_list(self):
        return [
            ListingData(
                url="https://example.org/adwokat/1",
                first_name="Jan",
                last_name="Kowalski",
                city="Warszawa",
                bar_assoc="Warszawa",
                status_raw="Wykonujący zawód"
            ),
            ListingData(
                url="https://example.org/adwokat/2",
                first_name="Anna",
                last_name="Nowak",
                city="Kraków",
                bar_assoc="Kraków",
                status_raw="Niewykonujący zawodu"
            )
        ]

    @pytest.fixture
    def sample_lawyer_list(self):
        return [
            Lawyer(
                license_id="WA-1234",
                first_name="Jan",
                last_name="Kowalski",
                status=LawyerStatus.ACTIVE,
                email="jan.kowalski@example.com",
                phone="123456789",
                bar_assoc="Warszawa",
                address=Address(city="Warszawa", postal_code="00-001", street="ul. Testowa 1")
            ),
            Lawyer(
                license_id="KR-5678",
                first_name="Anna",
                last_name="Nowak",
                status=LawyerStatus.NON_PRACTICING,
                email="anna.nowak@example.com",
                phone="987654321",
                bar_assoc="Kraków",
                address=Address(city="Kraków", postal_code="30-001", street="ul. Testowa 2")
            ),
            Lawyer(
                license_id="GD-9101",
                first_name="Piotr",
                last_name="Zieliński",
                status=LawyerStatus.RETIRED,
                email=None,
                phone=None,
                bar_assoc="Gdańsk",
                address=None
            )
        ]

    @pytest.mark.asyncio
    async def test_scrape_urls_success(self, mock_scraper, sample_listing_data_list, sample_lawyer_list):
        mock_scraper.listing_parser.parse.return_value = sample_listing_data_list
        mock_scraper.profile_parser.parse_profile.side_effect = sample_lawyer_list

        urls = {"http://example.com/page/1"}

        results = await mock_scraper.scrape_urls(urls)  # results has 2 lawyers

        assert len(results) == len(sample_listing_data_list)
        assert all(isinstance(r, Lawyer) for r in results)
        assert results[0].first_name == "Jan"
        assert results[1].first_name == "Anna"

        # Verify fetcher was called for listing pages
        assert mock_scraper.fetcher.fetch.call_count == len(urls) + len(sample_listing_data_list)

        # Verify listing parser was called
        assert mock_scraper.listing_parser.parse.call_count == len(urls)

        # Verify profile parser was called
        assert mock_scraper.profile_parser.parse_profile.call_count == len(sample_listing_data_list)

    @pytest.mark.asyncio
    async def test_scrape_urls_empty_listing_data(self, mock_scraper):
        mock_scraper.listing_parser.parse.return_value = []

        urls = {"http://example.com/page/1"}
        results = await mock_scraper.scrape_urls(urls)

        assert len(results) == 0
        mock_scraper.fetcher.fetch.assert_called_once()
        mock_scraper.listing_parser.parse.assert_called_once()
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_scrape_urls_profile_parse_failure(self, mock_scraper, sample_listing_data_list):
        mock_scraper.listing_parser.parse.return_value = sample_listing_data_list
        mock_scraper.profile_parser.parse_profile.return_value = None  # Simulate parse failure

        urls = {"http://example.com/page/1"}
        results = await mock_scraper.scrape_urls(urls)

        assert len(results) == 0
        assert mock_scraper.fetcher.fetch.call_count == len(urls) + len(sample_listing_data_list)
        assert mock_scraper.listing_parser.parse.call_count == len(urls)
        assert mock_scraper.profile_parser.parse_profile.call_count == len(sample_listing_data_list)

    @pytest.mark.asyncio
    async def test_scrape_urls_fetch_listing_failure(self, mock_scraper):
        # Simulating an error during listing page fetch
        mock_scraper.fetcher.fetch.side_effect = [None, "<html>profile</html>"]

        # Mocking parser (should not be called)
        mock_scraper.listing_parser.parse.return_value = [
            ListingData(url="...", first_name="A", last_name="B", city="C", bar_assoc="D", status_raw="E")
        ]

        # Mocking profile parser (should not be called)
        urls = {"http://example.com/page/1"}
        results = await mock_scraper.scrape_urls(urls)

        assert len(results) == 0
        assert mock_scraper.fetcher.fetch.call_count == 1

        mock_scraper.listing_parser.parse.assert_not_called()
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_scrape_urls_fetch_profile_failure(self, mock_scraper, sample_listing_data_list):
        # defining fetcher behavior: 1 success, 1 failure
        mock_scraper.fetcher.fetch.side_effect = ["<html>listing</html>", None]

        # return only 1st listing data to parser
        mock_scraper.listing_parser.parse.return_value = sample_listing_data_list[:1]

        # defining the value returned by the profile parser
        mock_scraper.profile_parser.parse_profile.return_value = Lawyer(
            license_id="ID", first_name="A", last_name="B", status=LawyerStatus.ACTIVE
        )

        urls = {"http://example.com/page/1"}
        results = await mock_scraper.scrape_urls(urls)

        assert len(results) == 0  # No lawyers should be returned
        assert mock_scraper.fetcher.fetch.call_count == 2
        assert mock_scraper.listing_parser.parse.call_count == 1
        # Parser should not be called, because fetch returned None
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_producer_adds_to_queue(self, mock_scraper, sample_listing_data_list):
        mock_scraper.listing_parser.parse.return_value = sample_listing_data_list
        queue = asyncio.Queue()
        urls = {"http://example.com/page/1"}

        await mock_scraper._producer(MagicMock(), urls, queue)

        assert queue.qsize() == len(sample_listing_data_list)
        assert await queue.get() == sample_listing_data_list[0]
        assert await queue.get() == sample_listing_data_list[1]

    @pytest.mark.asyncio
    async def test_consumer_processes_queue(self, mock_scraper, sample_listing_data_list, sample_lawyer_list):
        mock_scraper.profile_parser.parse_profile.side_effect = sample_lawyer_list

        queue = asyncio.Queue()
        results = []

        for item in sample_listing_data_list:
            queue.put_nowait(item)

        # Create a consumer task and let it run for a short while
        consumer_task = asyncio.create_task(mock_scraper._consumer(MagicMock(), queue, results))
        await queue.join()  # Wait for all items to be processed
        consumer_task.cancel()  # Cancel the consumer as it runs infinitely

        assert len(results) == len(sample_listing_data_list)
        assert results[0].first_name == "Jan"
        assert results[1].first_name == "Anna"
        assert mock_scraper.fetcher.fetch.call_count == len(sample_listing_data_list)
        assert mock_scraper.profile_parser.parse_profile.call_count == len(sample_listing_data_list)

    @pytest.mark.asyncio
    async def test_consumer_handles_fetch_error(self, mock_scraper, sample_listing_data_list):
        mock_scraper.fetcher.fetch.side_effect = [None, "<html>profile2</html>"]  # First profile fetch fails
        mock_scraper.profile_parser.parse_profile.return_value = Lawyer(
            license_id="ID2", first_name="Anna", last_name="Nowak", status=LawyerStatus.ACTIVE
        )
        queue = asyncio.Queue()
        results = []

        for item in sample_listing_data_list:
            queue.put_nowait(item)

        consumer_task = asyncio.create_task(mock_scraper._consumer(MagicMock(), queue, results))
        await queue.join()
        consumer_task.cancel()

        assert len(results) == 1  # Only one lawyer should be processed successfully
        assert results[0].first_name == "Anna"
        assert mock_scraper.fetcher.fetch.call_count == len(sample_listing_data_list)
        assert mock_scraper.profile_parser.parse_profile.call_count == 1

    @pytest.mark.asyncio
    async def test_consumer_handles_parse_error(self, mock_scraper, sample_listing_data_list):
        mock_scraper.fetcher.fetch.return_value = "<html>profile</html>"
        mock_scraper.profile_parser.parse_profile.side_effect = [None, Lawyer(
            license_id="ID2", first_name="Anna", last_name="Nowak", status=LawyerStatus.ACTIVE
        )]  # First profile parse fails
        queue = asyncio.Queue()
        results = []

        for item in sample_listing_data_list:
            queue.put_nowait(item)

        consumer_task = asyncio.create_task(mock_scraper._consumer(MagicMock(), queue, results))
        await queue.join()
        consumer_task.cancel()

        assert len(results) == 1  # Only one lawyer should be processed successfully
        assert results[0].first_name == "Anna"
        assert mock_scraper.fetcher.fetch.call_count == len(sample_listing_data_list)
        assert mock_scraper.profile_parser.parse_profile.call_count == len(sample_listing_data_list)

    @pytest.mark.asyncio
    async def test_producer_fetch_failure(self, mock_scraper):
        mock_scraper.fetcher.fetch.return_value = None  # Simulate fetch failure for listing page
        queue = asyncio.Queue()
        urls = {"http://example.com/page/1"}

        await mock_scraper._producer(MagicMock(), urls, queue)

        assert queue.qsize() == 0
        mock_scraper.fetcher.fetch.assert_called_once()
        mock_scraper.listing_parser.parse.assert_not_called()
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_producer_listing_parse_failure(self, mock_scraper):
        mock_scraper.fetcher.fetch.return_value = "<html>listing</html>"
        mock_scraper.listing_parser.parse.return_value = []  # Simulate parse failure for listing page
        queue = asyncio.Queue()
        urls = {"http://example.com/page/1"}

        await mock_scraper._producer(MagicMock(), urls, queue)

        assert queue.qsize() == 0
        mock_scraper.fetcher.fetch.assert_called_once()
        mock_scraper.listing_parser.parse.assert_called_once()
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_scrape_urls_no_urls(self, mock_scraper):
        results = await mock_scraper.scrape_urls(set())
        assert len(results) == 0
        mock_scraper.fetcher.fetch.assert_not_called()
        mock_scraper.listing_parser.parse.assert_not_called()
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_scrape_urls_exception_in_producer(self, mock_scraper, mocker):
        mocker.patch.object(mock_scraper.fetcher, 'fetch', side_effect=Exception("Producer error"))
        urls = {"http://example.com/page/1"}
        results = await mock_scraper.scrape_urls(urls)
        assert len(results) == 0
        mock_scraper.fetcher.fetch.assert_called_once()
        mock_scraper.listing_parser.parse.assert_not_called()
        mock_scraper.profile_parser.parse_profile.assert_not_called()

    @pytest.mark.asyncio
    async def test_scrape_urls_exception_in_consumer(self, mock_scraper, sample_listing_data_list, mocker):
        mock_scraper.listing_parser.parse.return_value = sample_listing_data_list
        mocker.patch.object(mock_scraper.profile_parser, 'parse_profile', side_effect=Exception("Consumer error"))
        urls = {"http://example.com/page/1"}
        results = await mock_scraper.scrape_urls(urls)
        assert len(results) == 0
        assert mock_scraper.fetcher.fetch.call_count == len(urls) + len(sample_listing_data_list)
        assert mock_scraper.listing_parser.parse.call_count == len(urls)
        assert mock_scraper.profile_parser.parse_profile.call_count == len(sample_listing_data_list)
