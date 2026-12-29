from app.config import settings
from app.connectors.mock import MockConnector
from app.connectors.microsoft_graph import MicrosoftGraphConnector
from app.connectors.jira import JiraConnector
from app.connectors.salesforce import SalesforceConnector
from app.connectors.workday import WorkdayConnector


def build_connectors():
    if settings.connector_mode == "mock":
        return [MockConnector(settings.tenant_id)]

    # Enable only connectors with complete configuration. One missing SaaS integration
    # must not prevent the API from starting or other configured connectors from running.
    connectors = []
    if settings.ms_graph_access_token:
        connectors.append(MicrosoftGraphConnector(
            settings.ms_graph_base_url, settings.ms_graph_access_token, settings.tenant_id
        ))
    if settings.jira_base_url and settings.jira_email and settings.jira_api_token:
        connectors.append(JiraConnector(
            settings.jira_base_url, settings.jira_email, settings.jira_api_token, settings.tenant_id
        ))
    if settings.salesforce_instance_url and settings.salesforce_access_token:
        connectors.append(SalesforceConnector(
            settings.salesforce_instance_url, settings.salesforce_access_token, settings.tenant_id
        ))
    if settings.workday_base_url and settings.workday_access_token:
        connectors.append(WorkdayConnector(
            settings.workday_base_url, settings.workday_access_token, settings.tenant_id
        ))
    return connectors
