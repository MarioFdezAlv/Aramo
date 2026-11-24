from rest_framework.authentication import SessionAuthentication


class StrictSessionAuthentication(SessionAuthentication):
    def authenticate(self, request):
        # Enforce CSRF for anonymous POST too, not only authenticated sessions.
        self.enforce_csrf(request)
        return super().authenticate(request)
