from django.db import migrations


def create_gate(apps, schema_editor):
    apps.get_model('audits', 'Gate').objects.get_or_create(pk=1)


class Migration(migrations.Migration):
    dependencies = [('audits', '0001_initial')]
    operations = [migrations.RunPython(create_gate, migrations.RunPython.noop)]
