from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        response = Response(data)
        response["X-Total-Count"] = self.page.paginator.count
        if self.get_next_link():
            response["X-Next-Page"] = self.page.next_page_number()
        if self.get_previous_link():
            response["X-Previous-Page"] = self.page.previous_page_number()
        return response
