from django import template

register = template.Library()

@register.filter
def other_user(conversation, user):
    if not conversation or not hasattr(conversation, 'get_other_user'):
        return None
    return conversation.get_other_user(user)
