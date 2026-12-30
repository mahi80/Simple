import boto3


class GlueCrawlerService:
    """Thin control-plane wrapper; crawler IAM permissions belong to the deployment role."""

    def __init__(self, region_name: str, crawler_name: str):
        if not crawler_name:
            raise ValueError("Glue crawler name is required")
        self.client = boto3.client("glue", region_name=region_name)
        self.crawler_name = crawler_name

    def start(self) -> dict:
        crawler = self.client.get_crawler(Name=self.crawler_name)["Crawler"]
        state = crawler["State"]
        if state == "READY":
            self.client.start_crawler(Name=self.crawler_name)
            return {"crawler": self.crawler_name, "status": "started"}
        return {"crawler": self.crawler_name, "status": state.lower()}

    def status(self) -> dict:
        crawler = self.client.get_crawler(Name=self.crawler_name)["Crawler"]
        return {
            "crawler": self.crawler_name,
            "state": crawler["State"].lower(),
            "last_crawl": crawler.get("LastCrawl", {}),
            "database_name": crawler.get("DatabaseName"),
        }
