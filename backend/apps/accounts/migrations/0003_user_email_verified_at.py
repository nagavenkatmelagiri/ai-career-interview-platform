from django.db import migrations, models
from django.db.models.functions import Now


def confirm_existing_accounts(apps, schema_editor):
    """People who registered before addresses were checked can go on as before."""
    apps.get_model("accounts", "User").objects.filter(email_verified_at=None).update(email_verified_at=Now())


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_deleted_at_user_experience_level_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="email_verified_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(confirm_existing_accounts, migrations.RunPython.noop),
    ]
