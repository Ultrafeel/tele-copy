from os import getenv
from telethon.sync import TelegramClient
from telethon.tl.types import User, Channel, ForumTopic
from dotenv import load_dotenv, find_dotenv
from typing import Tuple, Optional


def get_title(entity):
    '''
    Get title name of the chat user or channel.
    '''
    if type(entity) == User:
        return entity.first_name
    elif type(entity) == Channel:
        return entity.title


async def get_chat_ids(tg: TelegramClient, show_topics: bool = False):
    '''
    Get Dialogs: Chats, Groups and Channels from Telegram Client.
    If show_topics is True, also list topics for each chat.
    '''
    # Get chats, groups and channels
    dialogs = await tg.get_dialogs()
    
    # Print information about each chat
    for dialog in dialogs:
        print(f'\nChat ID: {dialog.id}, Chat Name: {dialog.name}')
        
        if show_topics and hasattr(dialog.entity, 'forum') and dialog.entity.forum:
            try:
                print('  Topics:')
                result = await tg(GetForumTopicsRequest(
                    channel=dialog.entity,
                    offset_date=None,
                    offset_id=0,
                    offset_topic=0,
                    limit=50
                ))
                for topic in result.topics:
                    print(f'    Topic ID: {topic.id}, Title: {topic.title}')
            except Exception as e:
                print(f'    Could not fetch topics: {e}')
    
    # Gather chat IDs
    chat_ids = [dialog.id for dialog in dialogs]
    return dialogs, chat_ids

def check_for_src_dst_id() -> Tuple[int, int, Optional[int], Optional[int]]:
    '''
    Confirm Source and Destination IDs are provided in environment variables
    Returns: (source_id, destination_id, source_topic_id, destination_topic_id)
    '''
    load_dotenv(find_dotenv())
    source_id = getenv("SOURCE", None)
    destination_id = getenv("DESTINATION", None)
    source_topic_id = getenv("SOURCE_TOPIC_ID", None)
    destination_topic_id = getenv("DESTINATION_TOPIC_ID", None)
    
    if not source_id or not destination_id:
        print("\nError: Please enter SOURCE and DESTINATION in .env file")
        exit(1)
    
    return (
        int(source_id), 
        int(destination_id),
        int(source_topic_id) if source_topic_id else None,
        int(destination_topic_id) if destination_topic_id else None
    )
