import re
from enum import Enum
from typing import Optional
from pydantic.dataclasses import dataclass
from pydantic import Field, field_validator, ConfigDict


@dataclass
class ListingData:
    """
    Temporary object for transferring data found in the list table to the profile parser.
    """
    url: str
    first_name: str
    last_name: str
    city: str
    bar_assoc: str
    status_raw: str


class LawyerStatus(Enum):
    """
    Representation of the different possible statuses of a lawyer.
    """
    ACTIVE = "Wykonujący zawód"
    NON_PRACTICING = "Niewykonujący zawodu"
    RETIRED = "Były adwokat"
    SUSPENDED = "Zawieszony"
    REMOVED = "Skreślony"
    UNKNOWN = "Nieznany"

    @classmethod
    def from_text(cls, text: str) -> 'LawyerStatus':
        """
        Parses a string and returns the corresponding LawyerStatus enum member.

        Args:
            text (str): The string representation of the lawyer's status.

        Returns:
            LawyerStatus: The corresponding enum member, or UNKNOWN if no match is found.
        """

        normalized_text = text.strip().lower()

        for status in cls:
            if status.value.lower() == normalized_text:
                return status
        return cls.UNKNOWN


@dataclass(frozen=True, config=ConfigDict(str_strip_whitespace=True))
class Address:
    """
    Represents the address of a lawyer's office.
    """

    city: str = Field(..., description="Miasto")
    postal_code: Optional[str] = Field(default=None, pattern=r"^\d{2}-\d{3}$", description="Kod pocztowy")
    street: Optional[str] = Field(default=None, description="Ulica")
    full_raw: Optional[str] = Field(default=None, description="Pełny adres (raw)")

    @field_validator('city')
    @classmethod
    def capitalize_city(cls, v: str) -> str:
        """
        Capitalizes the first letter of each word in the city name.
        """
        return v.title()

    @field_validator('street', mode='before')
    @classmethod
    def clean_street(cls, v: str) -> str:
        """
        Cleans and formats the street address.
        """

        # remove leading/trailing spaces and multiple spaces between words
        clean_v = re.sub(r'\s+', ' ', v)

        # remove leading/trailing spaces before and after '/'
        clean_v = re.sub(r'\s*/\s*', '/', clean_v)

        # capitalize first letter of each word
        clean_v = clean_v.title()

        # remove ul., al., pl., os. from the beginning of the string
        clean_v = re.sub(r'^(Ul\.|Al\.|Pl\.|Os\.)\s+', '', clean_v)

        return clean_v

    def __str__(self) -> str:
        if self.postal_code:
            return f"{self.postal_code} {self.city}"
        return self.city


@dataclass(config=ConfigDict(validate_assignment=True, str_strip_whitespace=True))
class Lawyer:
    """
    Represents a lawyer with their personal and professional details.
    """
    license_id: str = Field(..., description="Numer wpisu, np. WA-123")
    first_name: str = Field(..., description="Imię adwokata")
    last_name: str = Field(..., description="Nazwisko adwokata")
    status: LawyerStatus = Field(..., description="Status zawodowy adwokata")
    address: Optional[Address] = Field(default=None, description="Siedziba kancelarii")
    bar_assoc: Optional[str] = Field(default=None, description="Izba, w której pracuje adwokat")
    email: Optional[str] = Field(default=None, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$", description="Adres e-mail")
    phone: Optional[str] = Field(default=None, description="Numer telefonu")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    @property
    def is_active(self) -> bool:
        return self.status == LawyerStatus.ACTIVE

    @field_validator('license_id', mode="before")
    @classmethod
    def clean_license_id(cls, v: str) -> str:
        return v.replace('(', '').replace(')', '').upper()

    @field_validator('phone', mode='before')
    @classmethod
    def clean_phone(cls, v: Optional[str]) -> Optional[str]:
        if not v:
            return None

        # remove all non digit characters
        cleaned_phone = re.sub(r'[^\d]', '', v)
        # return last 9 digits
        return cleaned_phone[-9:]
