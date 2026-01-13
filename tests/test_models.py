import pytest

from src.models import Lawyer, LawyerStatus, Address, ListingData


class TestLawyerStatus:
    def test_from_text_active(self):
        assert LawyerStatus.from_text("Wykonujący zawód") == LawyerStatus.ACTIVE

    def test_from_text_non_practicing(self):
        assert LawyerStatus.from_text("Niewykonujący zawodu") == LawyerStatus.NON_PRACTICING

    def test_from_text_retired(self):
        assert LawyerStatus.from_text("Były adwokat") == LawyerStatus.RETIRED

    def test_from_text_suspended(self):
        assert LawyerStatus.from_text("Zawieszony") == LawyerStatus.SUSPENDED

    def test_from_text_removed(self):
        assert LawyerStatus.from_text("Skreślony") == LawyerStatus.REMOVED

    def test_from_text_unknown(self):
        assert LawyerStatus.from_text("Nieznany status") == LawyerStatus.UNKNOWN

    def test_from_text_case_insensitivity(self):
        assert LawyerStatus.from_text("wykonujący zawód") == LawyerStatus.ACTIVE

    def test_from_text_with_whitespace(self):
        assert LawyerStatus.from_text("  Wykonujący zawód  ") == LawyerStatus.ACTIVE


class TestAddress:
    def test_capitalize_city(self):
        address = Address(city="warszawa")
        assert address.city == "Warszawa"

    def test_clean_street_basic(self):
        address = Address(city="Warszawa", street="ulica testowa 10")
        assert address.street == "Ulica Testowa 10"

    def test_clean_street_multiple_spaces(self):
        address = Address(city="Warszawa", street="ulica   testowa   10")
        assert address.street == "Ulica Testowa 10"

    def test_clean_street_slash_spaces(self):
        address = Address(city="Warszawa", street="ulica testowa 10 / 5")
        assert address.street == "Ulica Testowa 10/5"

    def test_incorrect_postal_code_format(self):
        with pytest.raises(ValueError):
            Address(city="Warszawa", postal_code="12345")

    def test_postal_code_correct_format(self):
        address = Address(city="Warszawa", postal_code="12-345")
        assert address.postal_code == "12-345"


class TestLawyer:
    def test_lawyer_creation(self):
        lawyer = Lawyer(
            license_id="WA-1234",
            first_name="Jan",
            last_name="Kowalski",
            status=LawyerStatus.ACTIVE,
            email="jan.kowalski@example.com",
            phone="123456789",
            bar_assoc="Warszawska Izba Adwokacka",
            address=Address(city="Warszawa", postal_code="00-001", street="ul. Testowa 1")
        )
        assert lawyer.license_id == "WA-1234"
        assert lawyer.first_name == "Jan"
        assert lawyer.last_name == "Kowalski"
        assert lawyer.status == LawyerStatus.ACTIVE
        assert lawyer.email == "jan.kowalski@example.com"
        assert lawyer.phone == "123456789"
        assert lawyer.bar_assoc == "Warszawska Izba Adwokacka"
        assert lawyer.address.city == "Warszawa"

    def test_full_name_property(self):
        lawyer = Lawyer(
            license_id="WA-1234",
            first_name="Jan",
            last_name="Kowalski",
            status=LawyerStatus.ACTIVE
        )
        assert lawyer.full_name == "Jan Kowalski"

    def test_is_active_property(self):
        lawyer_active = Lawyer(
            license_id="WA-1234",
            first_name="Jan",
            last_name="Kowalski",
            status=LawyerStatus.ACTIVE
        )
        lawyer_inactive = Lawyer(
            license_id="WA-1235",
            first_name="Anna",
            last_name="Nowak",
            status=LawyerStatus.NON_PRACTICING
        )
        assert lawyer_active.is_active is True
        assert lawyer_inactive.is_active is False

    def test_clean_license_id(self):
        lawyer = Lawyer(
            license_id="(wa-123)",
            first_name="Jan",
            last_name="Kowalski",
            status=LawyerStatus.ACTIVE
        )
        assert lawyer.license_id == "WA-123"

    def test_clean_phone(self):
        lawyer = Lawyer(
            license_id="WA-1234",
            first_name="Jan",
            last_name="Kowalski",
            status=LawyerStatus.ACTIVE,
            phone="+48 123-456-789"
        )
        assert lawyer.phone == "123456789"

        lawyer_no_phone = Lawyer(
            license_id="WA-1234",
            first_name="Jan",
            last_name="Kowalski",
            status=LawyerStatus.ACTIVE,
            phone=None
        )
        assert lawyer_no_phone.phone is None

    def test_invalid_email_format(self):
        with pytest.raises(ValueError):
            Lawyer(
                license_id="WA-1234",
                first_name="Jan",
                last_name="Kowalski",
                status=LawyerStatus.ACTIVE,
                email="invalid-email"
            )