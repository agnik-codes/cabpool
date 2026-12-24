import logging

from django.db import connection

logger = logging.getLogger("django.server")


class QueryCountMiddleware:
    """Print how many database queries each page ran. Development only."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        count = 0

        def counter(execute, sql, params, many, context):
            nonlocal count
            count += 1
            return execute(sql, params, many, context)

        with connection.execute_wrapper(counter):
            response = self.get_response(request)

        response["X-Query-Count"] = str(count)
        logger.info("%s ran %s queries", request.path, count)
        return response
