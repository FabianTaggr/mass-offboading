"""
Excel parsers for different equipment list formats.

Each parser extracts equipment numbers from different Excel formats.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List
import pandas as pd


class EquipmentParser(ABC):
    """Abstract base class for equipment list parsers."""

    @abstractmethod
    def parse(self, file_path: Path) -> List[str]:
        """Parse Excel file and extract equipment IDs.

        Args:
            file_path: Path to Excel file

        Returns:
            List of equipment ID strings

        Raises:
            ValueError: If file format is invalid or required columns are missing
        """
        pass

    @abstractmethod
    def get_name(self) -> str:
        """Get parser name for display/selection."""
        pass


class RamirentParser(EquipmentParser):
    """Parser for Ramirent Excel format.

    Expects columns:
    - Object: Equipment number (required)
    - Location: Optional
    - Make: Optional
    - Model: Optional
    - EQ-status: Optional
    - etc.
    """

    def __init__(self, column_name: str = 'Object'):
        """Initialize parser.

        Args:
            column_name: Name of column containing equipment numbers (default: Object)
        """
        self.column_name = column_name

    def parse(self, file_path: Path) -> List[str]:
        """Parse Ramirent Excel file and extract equipment numbers.

        Args:
            file_path: Path to Excel file

        Returns:
            List of unique equipment ID strings

        Raises:
            ValueError: If Object column is missing
        """
        df = pd.read_excel(file_path)

        if self.column_name not in df.columns:
            available = ', '.join(df.columns)
            raise ValueError(
                f"Column '{self.column_name}' not found in Excel file. "
                f"Available columns: {available}"
            )

        # Extract equipment IDs, remove NaN, convert to string, get unique values
        equipment_ids = (
            df[self.column_name]
            .dropna()
            .astype(str)
            .str.strip()
            .unique()
            .tolist()
        )

        if not equipment_ids:
            raise ValueError(f"No equipment IDs found in column '{self.column_name}'")

        return equipment_ids

    def get_name(self) -> str:
        """Get parser name."""
        return "ramirent"


# Parser registry
PARSERS = {
    'ramirent': RamirentParser,
}


def get_parser(parser_name: str, **kwargs) -> EquipmentParser:
    """Get parser instance by name.

    Args:
        parser_name: Name of parser (e.g., 'ramirent')
        **kwargs: Additional arguments passed to parser constructor

    Returns:
        Parser instance

    Raises:
        ValueError: If parser name is not recognized
    """
    if parser_name not in PARSERS:
        available = ', '.join(PARSERS.keys())
        raise ValueError(
            f"Unknown parser '{parser_name}'. Available parsers: {available}"
        )

    return PARSERS[parser_name](**kwargs)


def list_parsers() -> List[str]:
    """Get list of available parser names."""
    return list(PARSERS.keys())
