from app.config import settings
from app.connectors.mock import MockConnector
from app.connectors.microsoft_graph import MicrosoftGraphConnector
from app.connectors.jira import JiraConnector
from app.connectors.salesforce import SalesforceConnector
from app.connectors.workday import WorkdayConnector

def build_connectors():
    if settings.connector_mode == "mock":
        return [MockConnector(settings.tenant_id)]
    return [
        MicrosoftGraphConnector(settings.ms_graph_base_url, settings.ms_graph_access_token, settings.tenant_id),
        JiraConnector(settings.jira_base_url, settings.jira_email, settings.jira_api_token, settings.tenant_id),
        SalesforceConnector(settings.salesforce_instance_url, settings.salesforce_access_token, settings.tenant_id),
        WorkdayConnector(settings.workday_base_url, settings.workday_access_token, settings.tenant_id),
    ]
