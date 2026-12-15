class PrivateAPIHeaders:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith(('/api/', '/admin/')):
            response['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
            response['Cache-Control'] = 'no-store'
            response['Referrer-Policy'] = 'same-origin' if request.path.startswith('/admin/') else 'no-referrer'
        return response
