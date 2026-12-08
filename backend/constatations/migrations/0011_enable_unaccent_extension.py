from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("constatations", "0010_constatation_created_by_constatation_team_and_more"),
    ]

    operations = [
        UnaccentExtension(),
    ]
