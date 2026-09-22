from fastapi import Request

from app.modules.database.services.mysql_metrics_sampler import MysqlMetricsSampler


def get_mysql_metrics_sampler(request: Request) -> MysqlMetricsSampler:
    return request.app.state.mysql_metrics_sampler
