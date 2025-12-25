from rest_framework import serializers
from .models import Notification
from accounts.serializers import UserSerializer
from community.serializers import CommentSerializer

class NotificationSerializer(serializers.ModelSerializer):
    sender = UserSerializer(read_only=True)
    recipient = UserSerializer(read_only=True)
    
    sender_id = serializers.ReadOnlyField(source='sender.id')
    sender_nickname = serializers.ReadOnlyField(source='sender.nickname')
    target_id = serializers.ReadOnlyField(source='target_object_id')
    target_type = serializers.ReadOnlyField(source='target_content_type.model') # 'article', 'comment', etc.
    related_object_id = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ('id', 'sender', 'recipient', 'verb', 'notification_type', 'sender_id', 'sender_nickname', 'target_id', 'target_type', 'related_object_id', 'read', 'timestamp')

    def get_related_object_id(self, obj):
        if obj.notification_type == 'new_comment' and obj.target:
            return obj.target.article.id
        if obj.notification_type == 'new_follower' and obj.sender:
            return obj.sender.id
        if obj.notification_type == 'new_like' and obj.target:
            return obj.target.id
        return None

