"""Azure AI Search index schema for policy chunks."""

from azure.identity import DefaultAzureCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    HnswParameters,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    VectorSearch,
    VectorSearchAlgorithmMetric,
    VectorSearchProfile,
)

from src.config import Settings

HNSW_CONFIGURATION_NAME = "policies-hnsw"
VECTOR_PROFILE_NAME = "policies-hnsw-profile"


def build_index(settings: Settings) -> SearchIndex:
    """Build the Azure AI Search index definition for policy chunks."""
    fields = [
        SearchField(
            name="id",
            type=SearchFieldDataType.String,
            key=True,
        ),
        SearchField(
            name="content",
            type=SearchFieldDataType.String,
            searchable=True,
        ),
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=settings.embedding_dimensions,
            vector_search_profile_name=VECTOR_PROFILE_NAME,
        ),
        SearchField(
            name="policy_id",
            type=SearchFieldDataType.String,
            filterable=True,
            facetable=True,
        ),
        SearchField(
            name="version",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SearchField(
            name="effective_date",
            type=SearchFieldDataType.String,
            filterable=True,
            sortable=True,
        ),
        SearchField(
            name="is_active",
            type=SearchFieldDataType.Boolean,
            filterable=True,
        ),
        SearchField(
            name="page_number",
            type=SearchFieldDataType.Int32,
            filterable=True,
            sortable=True,
        ),
    ]

    vector_search = VectorSearch(
        profiles=[
            VectorSearchProfile(
                name=VECTOR_PROFILE_NAME,
                algorithm_configuration_name=HNSW_CONFIGURATION_NAME,
            )
        ],
        algorithms=[
            HnswAlgorithmConfiguration(
                name=HNSW_CONFIGURATION_NAME,
                parameters=HnswParameters(metric=VectorSearchAlgorithmMetric.COSINE),
            )
        ],
    )

    return SearchIndex(
        name=settings.azure_search_index_name,
        fields=fields,
        vector_search=vector_search,
    )


def provision_index(settings: Settings) -> SearchIndex:
    """Create or update the configured Azure AI Search index."""
    with (
        DefaultAzureCredential() as credential,
        SearchIndexClient(
            endpoint=str(settings.azure_search_endpoint),
            credential=credential,
        ) as client,
    ):
        return client.create_or_update_index(build_index(settings))


def main() -> None:
    """Provision the Azure AI Search index from environment configuration."""
    settings = Settings()
    index = provision_index(settings)
    print(f"Provisioned Azure AI Search index '{index.name}'.")


if __name__ == "__main__":
    main()
