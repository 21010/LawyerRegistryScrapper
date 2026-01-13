import asyncio
import csv
import logging
from pathlib import Path
from typing import Any

from .interfaces import ILawyerRepository
from .models import Lawyer, Address, LawyerStatus

logger = logging.getLogger(__name__)


class CsvLawyerRepository(ILawyerRepository):
    """
    A repository implementation for storing and retrieving lawyer data in CSV format.
    """

    def __init__(self, output_dir: str = "output", filename: str = "adwokaci.csv"):
        self.output_dir = Path(output_dir)
        self.output_file = self.output_dir / filename

        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _flatten_lawyer(self, lawyer: Lawyer) -> dict[str, Any]:
        """
        Converts a Lawyer object into a flat dictionary suitable for CSV writing.

        Args:
            lawyer (Lawyer): The Lawyer object to be flattened.

        Returns:
            dict[str, Any]: A dictionary representing the flattened Lawyer object.
        """
        # Basic fields of the Lawyer object
        flat_data = {
            "ID": lawyer.license_id,
            "Imię": lawyer.first_name,
            "Nazwisko": lawyer.last_name,
            "Status": lawyer.status.value,
            "Email": lawyer.email if lawyer.email else "",
            "Telefon": lawyer.phone if lawyer.phone else "",
            "Izba": lawyer.bar_assoc
        }

        # Flattered address object fields
        if lawyer.address:
            flat_data["Miasto"] = lawyer.address.city
            flat_data["Kod pocztowy"] = lawyer.address.postal_code
            flat_data["Ulica"] = lawyer.address.street
            flat_data["Pełny adres (raw)"] = lawyer.address.full_raw if lawyer.address.full_raw else ""
        else:
            # Empty address object fields
            flat_data["Miasto"] = ""
            flat_data["Kod pocztowy"] = ""
            flat_data["Ulica"] = ""
            flat_data["Pełny adres (raw)"] = ""

        return flat_data

    def _save(self, lawyers: list[Lawyer]) -> None:
        """
        Saves a list of Lawyer objects to a CSV file.

        Args:
            lawyers (list[Lawyer]): A list of Lawyer objects to save.
        """
        if not lawyers:
            logger.warning("No data to save.")
            return

        # Headers for the CSV file
        fieldnames = [
            "ID", "Imię", "Nazwisko", "Status", "Email", "Telefon", "Izba",
            "Miasto", "Kod pocztowy", "Ulica", "Pełny adres (raw)"
        ]

        try:
            with open(self.output_file, mode='w', newline='', encoding='utf-8-sig') as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=fieldnames, delimiter=';')

                writer.writeheader()

                for lawyer in lawyers:
                    flat_row = self._flatten_lawyer(lawyer)
                    writer.writerow(flat_row)

            logger.info(f"Data saved to {self.output_file} successfully.")

        except IOError as e:
            logger.error(f"Error writing to CSV file: {e}")
            raise

    async def save(self, lawyer: Lawyer) -> None:
        """
        Save a single lawyer object to the CSV file.

        Args:
            lawyer (Lawyer): The Lawyer object to save.
        """
        await self.save_all([lawyer])

    async def save_all(self, lawyers: list[Lawyer]) -> None:
        """
        Save a list of lawyer objects to the CSV file asynchronously.

        Args:
            lawyers (list[Lawyer]): A list of Lawyer objects to save.
        """

        # Run the synchronous _save method in a thread pool executor
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._save, lawyers)

    def _read_sync(self, filepath: str | Path) -> list[Lawyer]:
        """
        Synchronously reads lawyer data from a CSV file.

        Args:
            filepath (str | Path): The path to the CSV file.

        Returns:
            list[Lawyer]: A list of Lawyer objects read from the file.
        """
        lawyers = []
        try:
            with open(filepath, mode='r', newline='', encoding='utf-8-sig') as csv_file:
                reader = csv.DictReader(csv_file, delimiter=';')
                for row in reader:
                    # Reconstruct Address object
                    address = None
                    city = row.get("Miasto")
                    if city:
                        address = Address(
                            city=city,
                            postal_code=row.get("Kod pocztowy") or None,
                            street=row.get("Ulica") or None,
                            full_raw=row.get("Pełny adres (raw)") or None
                        )

                    # Reconstruct Lawyer object
                    lawyer = Lawyer(
                        license_id=row["ID"],
                        first_name=row["Imię"],
                        last_name=row["Nazwisko"],
                        status=LawyerStatus.from_text(row["Status"]),
                        email=row.get("Email") or None,
                        phone=row.get("Telefon") or None,
                        bar_assoc=row.get("Izba") or None,
                        address=address
                    )
                    lawyers.append(lawyer)

            logger.info(f"Loaded {len(lawyers)} lawyers from {filepath}.")
        except FileNotFoundError:
            logger.warning(f"File not found: {filepath}. Returning empty list.")
        except Exception as e:
            logger.error(f"Error reading CSV file {filepath}: {e}")

        return lawyers

    async def get_all(self, filepath: str | Path) -> list[Lawyer]:
        """
        Retrieve all lawyer objects from the repository asynchronously.

        Args:
            filepath (str | Path): The path to the file from which to retrieve lawyer data.

        Returns:
            list[Lawyer]: A list of Lawyer objects.
        """
        if not Path(filepath).exists():
            logger.warning(f"File not found at {filepath}. Returning empty list.")
            return []

        # Run the synchronous _read_sync method in a thread pool executor
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._read_sync, filepath)
