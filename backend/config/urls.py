from django.contrib import admin
from django.urls import path
from audits import views
from leads import views as leads
from reports.views import pdf
from reports.offers import offers
from leads.contact import contact
from .site_views import site
from monitoring.views import statistics

admin.site.site_header = "Aramo · Panel privado"
admin.site.index_template = "admin/aramo_index.html"

urlpatterns = [
    path('api/site/', site),
    path('api/offers/', offers),
    path('api/contact/', contact),
    path('admin/statistics/', admin.site.admin_view(statistics), name='aramo-statistics'),
    path('admin/', admin.site.admin_view(statistics)),
    path('admin/', admin.site.urls), path('api/health/', views.health), path('api/csrf/', views.csrf),
    path('api/audits/', views.start), path('api/audits/<uuid:id>/', views.detail),
    path('api/audits/<uuid:id>/pdf/', pdf),
    path('api/leads/', leads.create), path('api/leads/delete/', leads.remove),
]
