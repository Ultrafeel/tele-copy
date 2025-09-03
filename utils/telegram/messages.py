from datetime import datetime, timedelta
from telethon.sync import TelegramClient
from telethon import errors
from telethon.tl.types import Message, MessageReplyHeader, MessageMediaDocument, MessageMediaWebPage
from telethon.tl.functions.messages import GetHistoryRequest, GetRepliesRequest, ForwardMessagesRequest
from typing import List, Optional, Union, Tuple, Dict, Any
import asyncio
import re
from dataclasses import dataclass


@dataclass
class MessageIdentifier:
    """Class to store detailed message identifier including chat and topic info."""
    message_id: int
    chat_id: int
    topic_id: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'message_id': self.message_id,
            'chat_id': self.chat_id,
            'topic_id': self.topic_id
        }
    
    @classmethod
    def from_message(cls, message) -> 'MessageIdentifier':
        """Create MessageIdentifier from a message object."""
        return cls(
            message_id=message.id,
            chat_id=message.chat_id,
            topic_id=getattr(message, 'reply_to', None) and message.reply_to.reply_to_top_id
        )

from .chat import check_for_src_dst_id

async def wait_with_feedback(wait_seconds: int, context: str = "") -> None:
    """Wait for specified seconds while providing feedback to the user.
    
    Args:
        wait_seconds: Number of seconds to wait
        context: Optional context message about why we're waiting
    """
    if wait_seconds <= 0:
        return
        
    resume_time = (datetime.now() + timedelta(seconds=wait_seconds)).strftime('%Y-%m-%d %H:%M:%S')
    
    if context:
        print(f"{context} Waiting for {wait_seconds} seconds...")
    else:
        print(f"Waiting for {wait_seconds} seconds...")
        
    print(f"Operation will resume at: {resume_time}")
    await asyncio.sleep(wait_seconds)


async def retry_pin_message(tg: TelegramClient, msg_info, max_retries=3):
    retry_count = 0
    base_delay = 5  # Start with 5 seconds delay
    
    while retry_count < max_retries:
        try:
            # Get the message by ID
            msg = await tg.get_messages(
                entity=msg_info['chat_id'],
                ids=msg_info['message_id']
            )
            
            if not msg:
                print(f"Message {msg_info['message_id']} not found in chat {msg_info['chat_id']}")
                return False
                
            # Try to pin the message
            smessage = await msg.pin(notify=False)
            if smessage:  # Delete the service message about pinning if any
                try:
                   await smessage.delete()
                except:
                    pass
            print(f"Successfully pinned message {msg_info['message_id']} in chat {msg_info['chat_id']}")
            return True
            
        except errors.FloodWaitError as e:
            wait_time = e.seconds + 5  # Add some buffer time
            context = f"Rate limited. Retry {retry_count + 1}/{max_retries} in {wait_time} seconds"
            await wait_with_feedback(wait_time, context)
            
        except Exception as e:
            wait_time = base_delay * (2 ** retry_count)
            context = f"Error pinning message {msg_info['message_id']} (attempt {retry_count + 1}/{max_retries}): {e}"
            await wait_with_feedback(wait_time, context)
            
        retry_count += 1
    
    print(f"Failed to pin message {msg_info['message_id']} after {max_retries} attempts")
    return False

# Get source and destination IDs with optional topic support
SOURCE_ID, DESTINATION_ID, SOURCE_TOPIC_ID, DESTINATION_TOPIC_ID = check_for_src_dst_id()
SRC_DST_LINKS = {}
ALLOWED_MESSAGE_TYPES= [
    MessageReplyHeader,
    Message
]


async def forward_source_messages(tg: TelegramClient, messages_list: list[Message], 
                               drop_orig_author_ids: int | list[int] | None = None) -> tuple[bool, list[int]]:
    """
    Forward messages from source to destination chat/topic.
    
    Args:
        tg: Telegram client instance
        messages_list: List of messages to forward
        drop_orig_author_ids: User ID(s) to drop from forwarding
        
    Returns:
        tuple: (success_status, failed_pin_ids) where:
            - success_status: bool indicating if all messages were processed successfully
            - failed_pin_ids: list of message IDs that failed to pin
    """
    failed_pin_ids = []
    # Reverse the list once before iteration
    reversed_messages = list(reversed(messages_list))
    i = 0
    ii = 0
    while ii < len(reversed_messages):
        message = reversed_messages[ii]
        i = ii; ii += 1  
        # Check if the message is of type Message and not MessageService
        if type(message) not in ALLOWED_MESSAGE_TYPES:
            if i != 0:  # Don't print for the first message which might be a service message
                print()
                print(f"ok. Skipping message {message.id} as it is not a supported message type")
                print(f"ok. Fetched message is a {type(message)} instead ")
                # print(f"ok. message : --> \n{message}")
                print()
            continue
        
        # Handle forwarded messages and author dropping
        fwds = [message.forward, message.fwd_from, message.forwards]
        drop_author = False
        
        if drop_orig_author_ids is not None:
            if fwds.count(None) < 3 and fwds[1] is None:
                print()
            else:
                if  fwds[1] is not None and fwds.count(None) != 2 :
                    print(f" interesting {i}")
                # Get user ID from the most reliable source first
                user_id = None
                
                # Try to get user_id from message.from_id first
                if hasattr(getattr(message, 'from_id', None), 'user_id') and fwds.count(None) == 3 :
                    user_id = message.from_id.user_id
                # Then try to get from fwd_from (forward info)
                elif fwds[1] is not None and fwds[0] is  None:
                    if hasattr(getattr(fwds[1], 'from_id', None), 'user_id'):
                        user_id = fwds[1].from_id.user_id
                    elif  hasattr(getattr(fwds[1], 'from_id', None), 'channel_id'):
                        user_id = fwds[1].from_id.channel_id
                    else:
                        user_id = None
                # Finally try to get from chat peer if available
                elif hasattr(getattr(message, '_chat_peer', None), 'channel_id') and fwds.count(None) == 3 :
                    user_id = message._chat_peer.channel_id
                else:
                    user_id = None

                # Check if user_id matches any of the drop_orig_author_ids
                if user_id is not None:
                    if isinstance(drop_orig_author_ids, int):
                        drop_author = (user_id == drop_orig_author_ids)
                    else:  # It's a list
                        drop_author = (user_id in drop_orig_author_ids)
        
        try:
            # Prepare common forward parameters
            if DESTINATION_TOPIC_ID:
                # Use ForwardMessagesRequest for topic forwarding
                result = await tg(ForwardMessagesRequest(
                    from_peer=SOURCE_ID,
                    id=[message.id],
                    to_peer=DESTINATION_ID,
                    top_msg_id=DESTINATION_TOPIC_ID,
                    silent=True,
                    drop_author=drop_author,
                    drop_media_captions=False,
                    noforwards=False
                ))
                
                # Get the forwarded message details from the result
                if result and hasattr(result, 'updates') and result.updates:
                    for update in result.updates:
                        if hasattr(update, 'id'):
                            # Get the forwarded message using the update ID
                            forwarded_message = await tg.get_messages(
                                DESTINATION_ID,
                                ids=update.id,
                                reply_to=DESTINATION_TOPIC_ID
                            )
                            if forwarded_message:
                                break
            else:
                # Regular forwarding for non-topic chats
                forwarded_message = await tg.forward_messages(
                    entity=DESTINATION_ID,
                    messages=message,
                    silent=True,
                    drop_author=drop_author
                )

            # Handle pinned messages
            if hasattr(message, 'pinned') and message.pinned:
                try:
                    smessage = await forwarded_message.pin(notify=False)
                    if smessage:  # Delete the service message about pinning if any
                        await smessage.delete()
                except errors.FloodWaitError as e:
                    print(f"Error pinning message {message.id}: {e}")
                    wait_time = e.seconds
                    print(f"Rate limit hit. Waiting {wait_time} seconds...")
                    failed_pin_ids.append(MessageIdentifier.from_message(message).to_dict())
                except Exception as e:
                    print(f"Error pinning message {message.id}: {e}")
                    failed_pin_ids.append(MessageIdentifier.from_message(message).to_dict())

        except Exception as e:
            print(f"Error forwarding message {message.id}: {e}")
            continue
            
    return len(failed_pin_ids) == 0, failed_pin_ids 


async def handle_source_messages(tg: TelegramClient, messages_list: list[Message]) -> dict:
    """
    Handle and process source messages, handling media groups appropriately.
    Returns a dictionary mapping source message IDs to destination message IDs.
    """
    src_dst_link = {}

    # Holds previous message after a new iteration starts
    # and the iteration does not fit in a group of media or is and new group of media.
    previous_message: Message = None #holds info about previous iteration to
    grouped_media_caption: str=None
    grouped_media: list=[]
    group_id: int = None  #Identifies the group id of a media message (2 messages with identical group ids are in the same group)

    # Iterates through collected messages in source chat
    for i, message in enumerate(reversed(messages_list)):
        # message = await tg.get_messages(SOURCE_ID, ids=message_id)

        # Check if the message is of type Message and not MessageService
        if type(message) not in ALLOWED_MESSAGE_TYPES:
            print()
            print(f"Skipping message {message.id} as it is not a supported message type")
            print(f"Error: Fetched message is a {type(message)} instead of one of these: \n{ALLOWED_MESSAGE_TYPES}")
            print()
            print(f"message raising error: --> \n{message}")
            print()
            continue


        # Store to previous message and add caption if message is a MEDIA with a CAPTION
        if message.message != "" and message.media is not None:
            grouped_media_caption=message.message
            previous_message = message

        # If new iteration(media message) is not part of a group of media (initiated previously),
        # after a grouped media has be initiated or created,
        # Send media(previously set as previous message) before sending current iteration(media)
        if message.grouped_id is None: # If message is not a grouped message(media)
            if grouped_media: # If a group of media messages is initiated but not sent/handled
                sent_file = await tg.send_file(DESTINATION_ID, grouped_media, caption=grouped_media_caption)
                src_dst_link[f"{previous_message.id}"] = sent_file[-1].id
                grouped_media=[]
            # Send a copy of the message
            await send_copy_message(tg, DESTINATION_ID, message)

        #assign a new group id if group id is empty
        elif group_id is None:
            grouped_media.append(message.media)
            group_id = message.grouped_id
            previous_message = message

        #if message is part of the existing group
        elif message.grouped_id == group_id:
            grouped_media.append(message.media)
            previous_message = message

        # if message media is not a part of an existing group of media,
        # Send the existing group of media
        # create a new group of media.
        elif message.grouped_id != group_id:
            print("new group for current message found! ")
            sent_file=await tg.send_file(DESTINATION_ID, grouped_media, caption=grouped_media_caption) #send existing group media
            src_dst_link[f"{previous_message.id}"] = sent_file[-1].id
            # refresh lists for a new group of media and new group id
            grouped_media = []
            group_id=[]
            # new group configuration
            grouped_media.append(message.media)
            group_id = message.grouped_id
        continue
    return src_dst_link


async def filter_messages(messages: List[Message], 
                         search_terms: Optional[List[str]] = None,
                         use_regex: bool = False,
                         case_sensitive: bool = False) -> List[Message]:
    """
    Filter messages based on search terms using different matching strategies.
    
    Args:
        messages: List of messages to filter
        search_terms: List of search terms (words or regex patterns)
        use_regex: If True, treat search_terms as regex patterns
        case_sensitive: If True, perform case-sensitive matching
    
    Returns:
        List of filtered messages
    """
    if not search_terms or not messages:
        return messages
    
    flags = 0 if case_sensitive else re.IGNORECASE
    filtered = []
    
    for message in messages:
        if not message or not message.message:
            continue
            
        text = message.message
        
        if use_regex:
            # Try each regex pattern
            for pattern in search_terms:
                try:
                    if re.search(pattern, text, flags):
                        filtered.append(message)
                        break
                except re.error:
                    print(f"Invalid regex pattern: {pattern}")
        else:
            # Simple word matching
            if not case_sensitive:
                text = text.lower()
            if any(term.lower() if not case_sensitive else term in text for term in search_terms):
                filtered.append(message)
    
    return filtered

async def collect_messages(tg: TelegramClient, chat_id: int, topic_id: Optional[int] = None):
    '''
    Get all messages in target chat or topic.
    
    Args:
        tg: Telegram client instance
        chat_id: ID of the chat or channel
        topic_id: Optional ID of the topic/thread
        
    Returns:
        List of message objects
    '''
    messages = []
    offset_id = 0
    limit = 100
    total_messages = 0
    total_count_limit = 0  # 0 means no limit

    while True:
        print(f"Collecting messages: {len(messages)}")
        
        if topic_id:
            # For topics, use GetRepliesRequest
            result = await tg(GetRepliesRequest(
                peer=chat_id,
                msg_id=topic_id,
                offset_id=offset_id,
                offset_date=None,
                add_offset=0,
                limit=limit,
                max_id=0,
                min_id=0,
                hash=0
            ))
            if not hasattr(result, 'messages') or not result.messages:
                break
            messages.extend(result.messages)
            if len(result.messages) < limit:
                break
            offset_id = messages[-1].id
        else:
            # For regular chats
            history = await tg(GetHistoryRequest(
                peer=chat_id,
                offset_id=offset_id,
                offset_date=None,
                add_offset=0,
                limit=limit,
                max_id=0,
                min_id=0,
                hash=0
            ))
            if not history.messages:
                break
            messages.extend(history.messages)
            offset_id = messages[-1].id
            total_messages = history.count
            
        if total_count_limit > 0 and len(messages) >= total_count_limit:
            break
            
    return messages


#Copy function for all message types
# ----------------------------------------------
async def send_copy_message(tg: TelegramClient, chat_recipient: int, message_obj: Message, ):
    '''
    Sends a message object to chat recipient.
    '''
    reply_message: Message = None #Holds message being replied to!
    link_preview: bool = False

    # if message is a reply to another message
    if message_obj.reply_to:
        try:
            reply_id_source = message_obj.reply_to.reply_to_msg_id
            reply_id_dest = SRC_DST_LINKS[f"{reply_id_source}"]
            reply_message = await tg.get_messages(chat_recipient, ids=reply_id_dest)
        except Exception as e:
            print()
            print(f"Error in send_copy_message function----> {e}")
            print(message_obj)

    if isinstance(message_obj.media, MessageMediaWebPage):
        message_obj.media = None
        link_preview = True
    sent_message_obj = None
    try:
        sent_message_obj = await tg.send_message(
            chat_recipient,
            message = message_obj.message,
            reply_to=reply_message,
            silent=message_obj.silent,
            file=message_obj.media,  # Assuming 'media' is the media file to send
            link_preview = link_preview
            # parse_mode=message_obj.parse_mode,
            # reply_markup=message_obj.reply_markup,
            # clear_draft=message_obj.clear_draft,
        )
    except Exception as e:
        print()
        print(message_obj)
        print(f"Error found while Sending message ----> {e}")

    # append message ID link from old message to new
    if sent_message_obj is not None:
        SRC_DST_LINKS[f"{message_obj.id}"] = sent_message_obj.id
    print(f"Message of ID ->{message_obj.id} sent successfully!")
    return sent_message_obj
