                                               

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='role',
            name='role_name',
            field=models.CharField(choices=[('Administrator', 'Administrator'), ('Student', 'Student'), ('Teacher', 'Teacher'), ('School Nurse', 'School Nurse'), ('Security Personnel', 'Security Personnel'), ('Parent/Guardian', 'Parent/Guardian')], max_length=50, unique=True),
        ),
    ]
