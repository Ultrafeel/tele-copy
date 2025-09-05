"""VK chat utilities for tele-copy project."""

from typing import Optional, Dict, List
import vk_api


def get_vk_chat_title(vk_api, chat_id: str) -> str:
    """Get VK chat title."""
    try:
        if chat_id.startswith('-'):
            # Group chat
            group_id = abs(int(chat_id))
            groups = vk_api.groups.getById(group_ids=[group_id])
            if groups:
                return groups[0].get('name', f'Group {group_id}')
        else:
            # Private chat
            user_id = int(chat_id)
            users = vk_api.users.get(user_ids=[user_id])
            if users:
                user = users[0]
                return f"{user.get('first_name', '')} {user.get('last_name', '')}".strip()
        
        return f"Chat {chat_id}"
    except Exception as e:
        print(f"Error getting VK chat title: {e}")
        return f"Chat {chat_id}"


def get_vk_chat_info(vk_api, chat_id: str) -> Dict:
    """Get detailed VK chat information."""
    try:
        if chat_id.startswith('-'):
            # Group chat
            group_id = abs(int(chat_id))
            groups = vk_api.groups.getById(group_ids=[group_id], fields=['members_count', 'description'])
            if groups:
                group = groups[0]
                return {
                    'id': chat_id,
                    'title': group.get('name', f'Group {group_id}'),
                    'type': 'group',
                    'members_count': group.get('members_count', 0),
                    'description': group.get('description', ''),
                    'screen_name': group.get('screen_name', ''),
                    'is_closed': group.get('is_closed', 0)
                }
        else:
            # Private chat or conversation
            try:
                # Try to get as conversation first
                conversations = vk_api.messages.getConversationsById(peer_ids=[int(chat_id)])
                if conversations and conversations.get('items'):
                    conv = conversations['items'][0]
                    chat_settings = conv.get('chat_settings', {})
                    return {
                        'id': chat_id,
                        'title': chat_settings.get('title', f'Chat {chat_id}'),
                        'type': 'conversation',
                        'members_count': chat_settings.get('members_count', 0),
                        'description': '',
                        'screen_name': '',
                        'is_closed': 0
                    }
            except Exception:
                pass
            
            # Fallback to user info
            user_id = int(chat_id)
            users = vk_api.users.get(user_ids=[user_id])
            if users:
                user = users[0]
                return {
                    'id': chat_id,
                    'title': f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
                    'type': 'user',
                    'members_count': 2,  # User + bot
                    'description': '',
                    'screen_name': user.get('screen_name', ''),
                    'is_closed': 0
                }
        
        return {
            'id': chat_id,
            'title': f'Chat {chat_id}',
            'type': 'unknown',
            'members_count': 0,
            'description': '',
            'screen_name': '',
            'is_closed': 0
        }
        
    except Exception as e:
        print(f"Error getting VK chat info: {e}")
        return {
            'id': chat_id,
            'title': f'Chat {chat_id}',
            'type': 'error',
            'members_count': 0,
            'description': f'Error: {e}',
            'screen_name': '',
            'is_closed': 0
        }


def list_vk_conversations(vk_api, count: int = 20) -> List[Dict]:
    """List VK conversations for chat selection."""
    try:
        conversations = vk_api.messages.getConversations(count=count, extended=1)
        
        result = []
        
        # Process conversations
        for item in conversations.get('items', []):
            conversation = item.get('conversation', {})
            peer = conversation.get('peer', {})
            peer_id = peer.get('id')
            peer_type = peer.get('type')
            
            last_message = item.get('last_message', {})
            
            # Get title based on peer type
            title = "Unknown"
            if peer_type == 'user':
                # Find user in profiles
                for profile in conversations.get('profiles', []):
                    if profile.get('id') == peer_id:
                        title = f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip()
                        break
            elif peer_type == 'chat':
                chat_settings = conversation.get('chat_settings', {})
                title = chat_settings.get('title', f'Chat {peer_id}')
            elif peer_type == 'group':
                # Find group in groups
                for group in conversations.get('groups', []):
                    if group.get('id') == abs(peer_id):
                        title = group.get('name', f'Group {abs(peer_id)}')
                        break
            
            result.append({
                'id': str(peer_id),
                'title': title,
                'type': peer_type,
                'last_message_text': last_message.get('text', '')[:50],
                'unread_count': conversation.get('unread_count', 0)
            })
        
        return result
        
    except Exception as e:
        print(f"Error listing VK conversations: {e}")
        return []


def check_vk_chat_access(vk_api, chat_id: str) -> bool:
    """Check if we have access to VK chat."""
    try:
        # Try to get conversation info
        conversations = vk_api.messages.getConversationsById(peer_ids=[int(chat_id)])
        return bool(conversations and conversations.get('items'))
    except Exception as e:
        print(f"Error checking VK chat access: {e}")
        return False


def resolve_vk_chat_id(vk_api, identifier: str) -> Optional[str]:
    """
    Resolve VK chat identifier to peer_id.
    Can handle:
    - Direct peer_id (numbers)
    - Screen names (domain names)
    - URLs
    """
    try:
        # If it's already a number, return as is
        if identifier.lstrip('-').isdigit():
            return identifier
        
        # Remove URL prefixes if present
        if 'vk.com/' in identifier:
            identifier = identifier.split('vk.com/')[-1]
        
        # Try to resolve as screen name
        try:
            result = vk_api.utils.resolveScreenName(screen_name=identifier)
            if result:
                obj_type = result.get('type')
                obj_id = result.get('object_id')
                
                if obj_type == 'user':
                    return str(obj_id)
                elif obj_type == 'group':
                    return f"-{obj_id}"
        except Exception:
            pass
        
        return None
        
    except Exception as e:
        print(f"Error resolving VK chat ID: {e}")
        return None
