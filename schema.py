from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class CDPField:
    name: str
    sql_type: str
    description: str
    required: bool = True


TARGET_CDP_SCHEMA: Dict[str, CDPField] = {
    "fan_id": CDPField(
        name="fan_id",
        sql_type="VARCHAR(50) PRIMARY KEY",
        description="Unique supporter or fan identifier from ticketing or CRM",
    ),
    "email": CDPField(
        name="email",
        sql_type="VARCHAR(255) NOT NULL",
        description="Primary email address used for identity resolution",
    ),
    "full_name": CDPField(
        name="full_name",
        sql_type="VARCHAR(150)",
        description="Full name of the fan or ticket buyer",
    ),
    "ticket_tier": CDPField(
        name="ticket_tier",
        sql_type="VARCHAR(100)",
        description="Seat category, stand, or hospitality package tier",
    ),
    "match_date": CDPField(
        name="match_date",
        sql_type="DATE",
        description="Event or match date normalized to YYYY-MM-DD",
    ),
    "total_spend_sek": CDPField(
        name="total_spend_sek",
        sql_type="DECIMAL(10, 2)",
        description="Ticket or merchandise purchase amount in SEK",
    ),
    "opt_in_marketing": CDPField(
        name="opt_in_marketing",
        sql_type="BIT",
        description="Marketing and newsletter consent flag (boolean)",
    ),
}
