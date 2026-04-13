"""
NCBI ClinVar Data Producer

Fetches clinical variants from NCBI's ClinVar database and publishes them to RabbitMQ.

Demonstrates:
- Async I/O with aiohttp
- NCBI E-utilities API integration
- Message queue publishing with pika
- XML parsing for bioinformatics data

Usage:
    python -m producer.ncbi_fetcher --disease "breast cancer" --max-results 50
"""
import asyncio
import json
import sys
import argparse
from xml.etree import ElementTree
from typing import AsyncGenerator, Dict, Any, List, Optional

try:
    import aiohttp
except ImportError:
    print("Please install aiohttp: pip install aiohttp")
    sys.exit(1)

try:
    import pika
except ImportError:
    print("Please install pika: pip install pika")
    sys.exit(1)

# Add parent directory to path for imports
sys.path.insert(0, str(__file__).rsplit("/", 2)[0])
from config.settings import Config, get_config


class NCBIVariantProducer:
    """
    Fetches genetic variants from NCBI ClinVar and publishes to RabbitMQ.
    
    This producer demonstrates:
    1. Async HTTP requests for efficient I/O
    2. NCBI E-utilities API (esearch + efetch)
    3. Message queue publishing patterns
    """
    
    # NCBI E-utilities endpoints
    ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
    ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self.connection: Optional[pika.BlockingConnection] = None
        self.channel = None
        self._published_count = 0
    
    def connect_rabbitmq(self) -> None:
        """Establish connection to RabbitMQ broker."""
        credentials = pika.PlainCredentials(
            self.config.RABBITMQ_USER,
            self.config.RABBITMQ_PASS
        )
        parameters = pika.ConnectionParameters(
            host=self.config.RABBITMQ_HOST,
            port=self.config.RABBITMQ_PORT,
            credentials=credentials,
            heartbeat=600,
            blocked_connection_timeout=300
        )
        
        try:
            self.connection = pika.BlockingConnection(parameters)
            self.channel = self.connection.channel()
            
            # Declare durable queue (survives broker restart)
            self.channel.queue_declare(
                queue=self.config.QUEUE_RAW_VARIANTS,
                durable=True
            )
            print(f"✓ Connected to RabbitMQ at {self.config.RABBITMQ_HOST}")
            
        except pika.exceptions.AMQPConnectionError as e:
            print(f"✗ Failed to connect to RabbitMQ: {e}")
            print("  Make sure RabbitMQ is running: docker-compose up -d")
            raise
    
    async def search_variants(
        self, 
        disease: str, 
        max_results: int = 100
    ) -> List[str]:
        """
        Search ClinVar for variant IDs related to a disease.
        
        Uses NCBI ESearch API to find relevant clinical variants.
        
        Args:
            disease: Disease name to search for (e.g., "breast cancer")
            max_results: Maximum number of variant IDs to return
            
        Returns:
            List of ClinVar variant IDs
        """
        params = {
            "db": "clinvar",
            "term": f"{disease}[disease/phenotype]",
            "retmax": max_results,
            "retmode": "json",
            "email": self.config.NCBI_EMAIL,
            "usehistory": "y"
        }
        
        if self.config.NCBI_API_KEY:
            params["api_key"] = self.config.NCBI_API_KEY
        
        async with aiohttp.ClientSession() as session:
            async with session.get(self.ESEARCH_URL, params=params) as resp:
                if resp.status != 200:
                    print(f"✗ NCBI search failed with status {resp.status}")
                    return []
                
                data = await resp.json()
                result = data.get("esearchresult", {})
                ids = result.get("idlist", [])
                total = result.get("count", 0)
                
                print(f"✓ Found {total} total variants, fetching {len(ids)}")
                return ids
    
    async def fetch_variant_summaries(
        self,
        variant_ids: List[str]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Fetch summary information for variants using ESummary.
        
        This is faster than EFetch for basic information.
        
        Args:
            variant_ids: List of ClinVar IDs to fetch
            
        Yields:
            Variant dictionaries with basic information
        """
        batch_size = 20
        
        for i in range(0, len(variant_ids), batch_size):
            batch = variant_ids[i:i + batch_size]
            
            params = {
                "db": "clinvar",
                "id": ",".join(batch),
                "retmode": "json",
                "email": self.config.NCBI_EMAIL
            }
            
            if self.config.NCBI_API_KEY:
                params["api_key"] = self.config.NCBI_API_KEY
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.ESUMMARY_URL, params=params) as resp:
                    if resp.status != 200:
                        print(f"  ⚠ Batch {i//batch_size + 1} failed")
                        continue
                    
                    data = await resp.json()
                    result = data.get("result", {})
                    
                    for uid in batch:
                        if uid in result:
                            variant_data = result[uid]
                            yield self._parse_summary(uid, variant_data)
            
            # Respect NCBI rate limits
            # Without API key: 3 requests/second
            # With API key: 10 requests/second
            delay = 0.1 if self.config.NCBI_API_KEY else 0.34
            await asyncio.sleep(delay)
    
    def _parse_summary(self, uid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Parse ESummary response into variant dictionary."""
        # Extract gene symbols from genes list
        genes = data.get("genes", [])
        gene_symbol = genes[0].get("symbol") if genes else None
        
        # Extract clinical significance
        clinical_sig = data.get("clinical_significance", {})
        significance = clinical_sig.get("description", "")
        
        # Extract conditions/traits
        trait_set = data.get("trait_set", [])
        conditions = [
            trait.get("trait_name", "")
            for trait in trait_set
            if trait.get("trait_name")
        ]
        
        return {
            "variation_id": uid,
            "variation_name": data.get("title", ""),
            "variation_type": data.get("obj_type", ""),
            "clinical_significance": significance,
            "gene_symbol": gene_symbol,
            "review_status": clinical_sig.get("review_status", ""),
            "conditions": conditions[:5],  # Limit to 5 conditions
            "accession": data.get("accession", ""),
            "source": "NCBI_ClinVar"
        }
    
    async def fetch_variant_details(
        self, 
        variant_ids: List[str]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Fetch detailed variant information using EFetch (XML).
        
        This provides more complete data but is slower than ESummary.
        
        Args:
            variant_ids: List of ClinVar IDs to fetch
            
        Yields:
            Variant dictionaries with detailed information
        """
        batch_size = 10
        
        for i in range(0, len(variant_ids), batch_size):
            batch = variant_ids[i:i + batch_size]
            
            params = {
                "db": "clinvar",
                "id": ",".join(batch),
                "rettype": "vcv",
                "retmode": "xml",
                "email": self.config.NCBI_EMAIL
            }
            
            if self.config.NCBI_API_KEY:
                params["api_key"] = self.config.NCBI_API_KEY
            
            async with aiohttp.ClientSession() as session:
                async with session.get(self.EFETCH_URL, params=params) as resp:
                    if resp.status != 200:
                        print(f"  ⚠ Batch {i//batch_size + 1} failed")
                        continue
                    
                    xml_content = await resp.text()
                    variants = self._parse_clinvar_xml(xml_content)
                    
                    for variant in variants:
                        yield variant
            
            # Respect rate limits
            delay = 0.1 if self.config.NCBI_API_KEY else 0.34
            await asyncio.sleep(delay)
    
    def _parse_clinvar_xml(self, xml_content: str) -> List[Dict[str, Any]]:
        """
        Parse ClinVar XML response into variant dictionaries.
        
        Handles the complex VCV (Variation Archive) XML format.
        """
        variants = []
        
        try:
            root = ElementTree.fromstring(xml_content)
            
            # Find all VariationArchive records
            for record in root.findall(".//VariationArchive"):
                variant = {
                    "variation_id": record.get("VariationID", ""),
                    "variation_name": record.get("VariationName", ""),
                    "variation_type": record.get("VariationType", ""),
                    "accession": record.get("Accession", ""),
                    "clinical_significance": self._find_text(
                        record, ".//ClinicalSignificance/Description"
                    ),
                    "review_status": self._find_text(
                        record, ".//ClinicalSignificance/ReviewStatus"
                    ),
                    "gene_symbol": self._find_attr(
                        record, ".//Gene", "Symbol"
                    ),
                    "conditions": self._find_conditions(record),
                    "source": "NCBI_ClinVar_XML"
                }
                variants.append(variant)
                
        except ElementTree.ParseError as e:
            print(f"  ⚠ XML parsing error: {e}")
        
        return variants
    
    def _find_text(self, element, xpath: str) -> Optional[str]:
        """Safely find text content of an XML element."""
        found = element.find(xpath)
        return found.text if found is not None else None
    
    def _find_attr(self, element, xpath: str, attr: str) -> Optional[str]:
        """Safely find attribute of an XML element."""
        found = element.find(xpath)
        return found.get(attr) if found is not None else None
    
    def _find_conditions(self, record) -> List[str]:
        """Extract condition/trait names from a ClinVar record."""
        conditions = []
        for trait in record.findall(".//TraitSet/Trait"):
            name = trait.find("Name/ElementValue")
            if name is not None and name.text:
                conditions.append(name.text)
        return conditions[:5]  # Limit to 5
    
    def publish_variant(self, variant: Dict[str, Any]) -> bool:
        """
        Publish a variant to the RabbitMQ queue.
        
        Args:
            variant: Variant dictionary to publish
            
        Returns:
            True if published successfully
        """
        if not self.channel:
            print("✗ Not connected to RabbitMQ")
            return False
        
        try:
            message = json.dumps(variant)
            self.channel.basic_publish(
                exchange='',
                routing_key=self.config.QUEUE_RAW_VARIANTS,
                body=message,
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                    content_type='application/json'
                )
            )
            self._published_count += 1
            return True
            
        except Exception as e:
            print(f"✗ Failed to publish variant: {e}")
            return False
    
    async def run(
        self, 
        disease: str = "breast cancer", 
        max_results: int = 50,
        use_summary: bool = True
    ) -> int:
        """
        Main producer workflow.
        
        Args:
            disease: Disease to search for
            max_results: Maximum variants to fetch
            use_summary: Use faster ESummary (True) or detailed EFetch (False)
            
        Returns:
            Number of variants published
        """
        print(f"\n{'='*60}")
        print(f"🧬 NCBI ClinVar Variant Producer")
        print(f"{'='*60}")
        print(f"Disease: {disease}")
        print(f"Max results: {max_results}")
        print(f"Mode: {'Summary (fast)' if use_summary else 'Detailed (slow)'}")
        print(f"{'='*60}\n")
        
        # Connect to RabbitMQ
        self.connect_rabbitmq()
        
        # Search for variants
        print(f"🔍 Searching NCBI ClinVar for: {disease}")
        variant_ids = await self.search_variants(disease, max_results)
        
        if not variant_ids:
            print("✗ No variants found")
            return 0
        
        # Fetch and publish variants
        print(f"📡 Fetching and publishing variants...")
        
        fetcher = (
            self.fetch_variant_summaries(variant_ids)
            if use_summary
            else self.fetch_variant_details(variant_ids)
        )
        
        async for variant in fetcher:
            self.publish_variant(variant)
            
            # Progress indicator
            if self._published_count % 10 == 0:
                print(f"   Published {self._published_count} variants...")
        
        print(f"\n✓ Published {self._published_count} variants to queue")
        print(f"  Queue: {self.config.QUEUE_RAW_VARIANTS}")
        
        # Cleanup
        if self.connection:
            self.connection.close()
        
        return self._published_count


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Fetch variants from NCBI ClinVar and publish to RabbitMQ"
    )
    parser.add_argument(
        "--disease", "-d",
        default="breast cancer",
        help="Disease to search for (default: breast cancer)"
    )
    parser.add_argument(
        "--max-results", "-n",
        type=int,
        default=50,
        help="Maximum variants to fetch (default: 50)"
    )
    parser.add_argument(
        "--detailed",
        action="store_true",
        help="Use detailed XML fetch instead of summary (slower)"
    )
    
    args = parser.parse_args()
    
    producer = NCBIVariantProducer()
    asyncio.run(
        producer.run(
            disease=args.disease,
            max_results=args.max_results,
            use_summary=not args.detailed
        )
    )


if __name__ == "__main__":
    main()
