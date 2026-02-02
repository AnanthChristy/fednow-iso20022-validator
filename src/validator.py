import os
from lxml import etree

class FedNowValidator:
    """
    Validator for FedNow ISO 20022 payment messages.
    Ensures that payment instructions conform to the strict schema definitions 
    required by the Federal Reserve's instant payment rails.
    
    This validation step is critical for maintaining interoperability across 
    US Community Banks and ensuring zero-downtime transaction processing.
    """

    def __init__(self, schema_path):
        """
        Initialize the validator with a specific XSD schema.
        
        Args:
            schema_path (str): Path to the .xsd file.
            
        Raises:
            FileNotFoundError: If the schema file does not exist.
            etree.XMLSchemaParseError: If the schema itself is invalid.
        """
        if not os.path.exists(schema_path):
            raise FileNotFoundError(f"Schema file not found at: {schema_path}")
            
        try:
            schema_doc = etree.parse(schema_path)
            self.schema = etree.XMLSchema(schema_doc)
            print(f"✅ Loaded FedNow XSD Schema from {schema_path}")
        except Exception as e:
            print(f"❌ Critical Error: Failed to load XSD Schema. {e}")
            raise

    def validate_structure(self, xml_path):
        """
        Validates an XML file against the loaded XSD schema.
        
        This method checks for structural integrity, required fields, and 
        data type correctness (e.g., currency formats, character limits).
        Strict validation prevents malformed packets from entering the 
        national payment network.
        
        Args:
            xml_path (str): Path to the XML payment file.
            
        Returns:
            bool: True if valid, False otherwise.
        """
        if not os.path.exists(xml_path):
            print(f"❌ Error: Payment file not found at {xml_path}")
            return False

        try:
            doc = etree.parse(xml_path)
            self.schema.assertValid(doc)
            print(f"✅ Structure Validated: {xml_path} is compliant with FedNow specs.")
            return True
        except etree.DocumentInvalid as e:
            print(f"❌ Validation Failed for {xml_path}:")
            for error in e.error_log:
                print(f"   - Line {error.line}: {error.message}")
            return False
        except Exception as e:
            print(f"❌ Unexpected error during validation: {e}")
            return False
