from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    connector_mode: str = "mock"
    tenant_id: str = "demo-tenant"
    database_url: str = "postgresql+asyncpg://enterprise:enterprise@postgres:5432/enterprise"
    neo4j_uri: str = "bolt://neo4j:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "change-me-local"
    opensearch_host: str = "opensearch"
    opensearch_port: int = 9200
    opensearch_user: str = ""
    opensearch_password: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    ms_graph_base_url: str = "https://graph.microsoft.com/v1.0"
    ms_graph_access_token: str = ""
    jira_base_url: str = ""
    jira_email: str = ""
    jira_api_token: str = ""
    salesforce_instance_url: str = ""
    salesforce_access_token: str = ""
    workday_base_url: str = ""
    workday_access_token: str = ""

settings = Settings()
