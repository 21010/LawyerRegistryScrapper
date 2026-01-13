import pytest

from src.models import Lawyer, LawyerStatus, Address
from src.repository import CsvLawyerRepository


@pytest.fixture
def temp_csv_file(tmp_path):
    """Fixture to create a temporary CSV file path for testing."""
    return tmp_path / "test_adwokaci.csv"


@pytest.fixture
def sample_lawyers() -> list[Lawyer]:
    """Fixture to provide sample Lawyer objects for testing."""
    address1 = Address(city="Warszawa", postal_code="00-001", street="ul. Testowa 1")
    address2 = Address(city="Kraków", postal_code="30-002", street="al. Słowackiego 2")

    lawyer1 = Lawyer(
        license_id="WA-1234",
        first_name="Jan",
        last_name="Kowalski",
        status=LawyerStatus.ACTIVE,
        email="jan.kowalski@example.com",
        phone="123456789",
        bar_assoc="Warszawa",
        address=address1
    )
    lawyer2 = Lawyer(
        license_id="KR-5678",
        first_name="Anna",
        last_name="Nowak",
        status=LawyerStatus.NON_PRACTICING,
        email="anna.nowak@example.com",
        phone="987654321",
        bar_assoc="Kraków",
        address=address2
    )
    lawyer3 = Lawyer(
        license_id="GD-9101",
        first_name="Piotr",
        last_name="Zieliński",
        status=LawyerStatus.RETIRED,
        email=None,
        phone=None,
        bar_assoc="Gdańsk",
        address=None
    )
    return [lawyer1, lawyer2, lawyer3]


@pytest.mark.asyncio
class TestCsvLawyerRepository:
    async def test_save_all_and_get_all(self, temp_csv_file, sample_lawyers):
        repository = CsvLawyerRepository(filename=temp_csv_file.name, output_dir=temp_csv_file.parent)
        await repository.save_all(sample_lawyers)

        # Verify file content
        with open(temp_csv_file, mode='r', newline='', encoding='utf-8-sig') as f:
            content = f.read()
            assert "WA-1234;Jan;Kowalski;Wykonujący zawód;jan.kowalski@example.com;123456789;Warszawa;Warszawa;00-001;Testowa 1;" in content
            assert "KR-5678;Anna;Nowak;Niewykonujący zawodu;anna.nowak@example.com;987654321;Kraków;Kraków;30-002;Słowackiego 2;" in content
            assert "GD-9101;Piotr;Zieliński;Były adwokat;;;Gdańsk;;;;" in content

        loaded_lawyers = await repository.get_all(temp_csv_file)

        assert len(loaded_lawyers) == len(sample_lawyers)
        assert loaded_lawyers[0].license_id == sample_lawyers[0].license_id
        assert loaded_lawyers[0].first_name == sample_lawyers[0].first_name
        assert loaded_lawyers[0].address.city == sample_lawyers[0].address.city
        assert loaded_lawyers[2].address is None
        assert loaded_lawyers[2].email is None

    async def test_save_single_lawyer(self, temp_csv_file, sample_lawyers):
        repository = CsvLawyerRepository(filename=temp_csv_file.name, output_dir=temp_csv_file.parent)
        lawyer = sample_lawyers[0]
        await repository.save(lawyer)

        loaded_lawyers = await repository.get_all(temp_csv_file)
        assert len(loaded_lawyers) == 1
        assert loaded_lawyers[0].license_id == lawyer.license_id

    async def test_get_all_non_existent_file(self, temp_csv_file):
        repository = CsvLawyerRepository(filename=temp_csv_file.name, output_dir=temp_csv_file.parent)
        loaded_lawyers = await repository.get_all("non_existent_file.csv")
        assert len(loaded_lawyers) == 0

    async def test_save_empty_list(self, temp_csv_file):
        repository = CsvLawyerRepository(filename=temp_csv_file.name, output_dir=temp_csv_file.parent)
        await repository.save_all([])
        assert not temp_csv_file.exists() or temp_csv_file.stat().st_size == 0  # File might be created but empty, or not created at all

    async def test_flatten_lawyer(self, temp_csv_file, sample_lawyers):
        repository = CsvLawyerRepository(filename=temp_csv_file.name, output_dir=temp_csv_file.parent)
        lawyer = sample_lawyers[0]
        flat_data = repository._flatten_lawyer(lawyer)

        assert flat_data["ID"] == "WA-1234"
        assert flat_data["Imię"] == "Jan"
        assert flat_data["Nazwisko"] == "Kowalski"
        assert flat_data["Status"] == "Wykonujący zawód"
        assert flat_data["Email"] == "jan.kowalski@example.com"
        assert flat_data["Telefon"] == "123456789"
        assert flat_data["Izba"] == "Warszawa"
        assert flat_data["Miasto"] == "Warszawa"
        assert flat_data["Kod pocztowy"] == "00-001"
        assert flat_data["Ulica"] == "Testowa 1"
        assert flat_data["Pełny adres (raw)"] == ""

    async def test_flatten_lawyer_no_address(self, temp_csv_file, sample_lawyers):
        repository = CsvLawyerRepository(filename=temp_csv_file.name, output_dir=temp_csv_file.parent)
        lawyer = sample_lawyers[2]  # Lawyer with no address
        flat_data = repository._flatten_lawyer(lawyer)

        assert flat_data["ID"] == "GD-9101"
        assert flat_data["Miasto"] == ""
        assert flat_data["Kod pocztowy"] == ""
        assert flat_data["Ulica"] == ""
        assert flat_data["Pełny adres (raw)"] == ""
        assert flat_data["Email"] == ""
        assert flat_data["Telefon"] == ""
        assert flat_data["Izba"] == "Gdańsk"
        assert flat_data["Imię"] == "Piotr"
        assert flat_data["Nazwisko"] == "Zieliński"
        assert flat_data["Status"] == "Były adwokat"
