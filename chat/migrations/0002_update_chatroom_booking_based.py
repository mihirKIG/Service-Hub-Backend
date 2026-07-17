# Generated manually to handle booking-based chat room design

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def delete_chatrooms_without_booking(apps, schema_editor):
    """Delete existing chat rooms that don't have a booking"""
    ChatRoom = apps.get_model('chat', 'ChatRoom')
    # Delete chat rooms without a booking
    ChatRoom.objects.filter(booking__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('chat', '0001_initial'),
        ('bookings', '0001_initial'),
    ]

    operations = [
        # Step 1: Remove old unique_together constraint
        migrations.AlterUniqueTogether(
            name='chatroom',
            unique_together=set(),
        ),
        
        # Step 2: Delete chat rooms without bookings
        migrations.RunPython(delete_chatrooms_without_booking, migrations.RunPython.noop),
        
        # Step 3: Change booking field from ForeignKey to OneToOneField
        migrations.AlterField(
            model_name='chatroom',
            name='booking',
            field=models.OneToOneField(
                help_text='Each booking has one dedicated chat room',
                on_delete=django.db.models.deletion.CASCADE,
                related_name='chatroom',
                to='bookings.booking'
            ),
        ),
        
        # Step 4: Add database indexes for better query performance
        migrations.AddIndex(
            model_name='chatroom',
            index=models.Index(fields=['customer', '-updated_at'], name='chat_rooms_custome_idx'),
        ),
        migrations.AddIndex(
            model_name='chatroom',
            index=models.Index(fields=['provider', '-updated_at'], name='chat_rooms_provide_idx'),
        ),
        migrations.AddIndex(
            model_name='chatroom',
            index=models.Index(fields=['booking'], name='chat_rooms_booking_idx'),
        ),
    ]
