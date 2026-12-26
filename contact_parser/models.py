from pydantic import BaseModel, ConfigDict, Field


class ContactInfo(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    full_name: str | None = None
    short_name: str | None = None
    legal_address: str | None = None
    postal_address: str | None = None
    actual_address: str | None = None
    inn: str | None = None
    kpp: str | None = None
    ogrn: str | None = None
    okpo: str | None = None
    okato: str | None = None
    oktmo: str | None = None
    okved: str | None = None
    okfs: str | None = None
    okopf: str | None = None
    okogu: str | None = None
    bank_name: str | None = None
    bik: str | None = None
    checking_account: str | None = None
    correspondent_account: str | None = None
    director_name: str | None = None
    director_position: str | None = None


class ParseResult(BaseModel):
    url: str
    contact_page_url: str | None = None
    result: ContactInfo | None = None
    error: str | None = None
    warning: str | None = None
