from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='jobdescription',
            name='visibility',
            field=models.CharField(
                choices=[('PRIVATE', 'Private'), ('OPEN', 'Open'), ('CLOSED', 'Closed')],
                default='PRIVATE', max_length=10),
        ),
    ]
