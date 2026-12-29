from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_env: str = "development"
    connector_mode: str = "mock"
    tenant_id: str = "demo-tenant"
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
