"""VK message handling utilities for tele-copy project."""

import asyncio
import random
import urllib.request as ur
import re
from typing import List, Dict, Optional, Any
from os import getenv, makedirs
from PIL import Image
import os
import time
import datetime


def current_time():
    """Get current time formatted as HH:MM:SS."""
    delta = datetime.timedelta(hours=3)
    utc = datetime.timezone.utc
    fmt = '%H:%M:%S'
    time_obj = (datetime.datetime.now(utc) + delta)
    timestr = time_obj.strftime(fmt)
    return timestr


def get_user_name(vk_api, msg: Dict) -> Optional[str]:
    """Get user name from VK message."""
    if int(msg.get('from_id', 0)) < 0:
        return None
    
    try:
        dataname = vk_api.users.get(user_ids=msg.get('from_id'))
        name = str(dataname[0]['first_name'] + ' ' + dataname[0]['last_name'])
        return name
    except Exception:
        return "Unknown User"


def get_attachments(vk_api, msg: Dict) -> List[Dict]:
    """Extract attachments from VK message."""
    if not msg.get('attachments'):
        return []
    
    attach_list = []
    
    for att in msg['attachments']:
        att_type = att.get('type')
        attachment = att[att_type]
        attachments = None
        
        if att_type == 'photo':
            # Get the best quality photo
            for photo_type in attachment.get('sizes', []):
                if photo_type.get('type') in ['w', 'z', 'y', 'x']:
                    attachments = photo_type.get('url')
                    break
        
        elif att_type == 'doc':
            doc_type = attachment.get('type')
            if doc_type not in [3, 4, 5]:  # Not gif, sticker, or audio message
                att_type = 'other'
            if attachment.get('url'):
                attachments = attachment.get('url')
        
        elif att_type == 'sticker':
            for sticker in attachment.get('images', []):
                if sticker.get('width') == 128:
                    attachments = sticker.get('url')
                    break
        
        elif att_type == 'audio':
            attachments = f"🎵 {attachment.get('artist', 'Unknown')} - {attachment.get('title', 'Unknown')} 🎵"
            att_type = 'other'
        
        elif att_type == 'audio_message':
            attachments = attachment.get('link_ogg')
        
        elif att_type == 'video':
            owner_id = str(attachment.get('owner_id'))
            video_id = str(attachment.get('id'))
            access_key = str(attachment.get('access_key', ''))
            
            full_url = f"{owner_id}_{video_id}_{access_key}" if access_key else f"{owner_id}_{video_id}"
            
            try:
                video_info = vk_api.video.get(videos=full_url)['items'][0]
                attachments = video_info.get('player')
            except Exception:
                attachments = f"https://vk.com/video{owner_id}_{video_id}"
        
        elif att_type == 'graffiti':
            att_type = 'other'
            attachments = attachment.get('url')
        
        elif att_type == 'link':
            att_type = 'other'
            attachments = attachment.get('url')
        
        elif att_type == 'wall':
            att_type = 'other'
            from_id = str(attachment.get('from_id'))
            post_id = str(attachment.get('id'))
            attachments = f"https://vk.com/wall{from_id}_{post_id}"
        
        elif att_type == 'wall_reply':
            att_type = 'other'
            owner_id = str(attachment.get('owner_id'))
            reply_id = str(attachment.get('id'))
            post_id = str(attachment.get('post_id'))
            attachments = f"https://vk.com/wall{owner_id}_{post_id}?reply={reply_id}"
        
        elif att_type == 'poll':
            att_type = 'other'
            owner_id = str(attachment.get('owner_id'))
            poll_id = str(attachment.get('id'))
            attachments = f"https://vk.com/poll{owner_id}_{poll_id}"
        
        if attachments:
            attach_list.append({
                'type': att_type,
                'link': attachments
            })
    
    return attach_list


def get_fwd_messages(vk_api, msg: Dict) -> Optional[List[Dict]]:
    """Get forwarded messages from VK message."""
    if not msg.get('fwd_messages'):
        return None
    
    fwd_list = []
    for f in msg.get('fwd_messages', []):
        user_name = get_user_name(vk_api, f)
        fwd_list.append({
            'id': str(f.get('conversation_message_id', f.get('id', 'unknown'))),
            'body': f.get('text', ''),
            'userName': user_name
        })
    
    return fwd_list


def get_reply_message(msg: Dict) -> Optional[str]:
    """Get reply message ID from VK message."""
    if not msg.get('reply_message'):
        return None
    
    return str(msg.get('reply_message').get('conversation_message_id', ''))


async def collect_vk_messages(vk_api, chat_id: str, count: int = None) -> List[Dict]:
    """
    Collect messages from VK conversation.
    This is the high-priority bulk message copying feature.
    
    Args:
        vk_api: VK API instance
        chat_id: VK chat/conversation ID
        count: Maximum number of messages to collect (None = all messages)
    """
    try:
        # Convert chat_id to appropriate format for VK API
        if chat_id.startswith('-'):
            # Group chat
            peer_id = int(chat_id)
        else:
            # Private chat or local chat ID
            peer_id = int(chat_id)
        
        print(f"Collecting messages from VK chat: {chat_id}")
        
        all_processed_messages = []
        offset = 0
        batch_size = 200  # VK API limitation
        
        while True:
            print(f"Fetching messages batch: offset={offset}, count={batch_size}")
            
            # Get conversation history batch
            messages = vk_api.messages.getHistory(
                peer_id=peer_id,
                count=batch_size,
                offset=offset,
                rev=1  # Get messages in chronological order (oldest first)
            )
            
            if not messages or 'items' not in messages or not messages['items']:
                print("No more messages found")
                break
            
            batch_processed = []
            
            for msg in messages['items']:
                # Skip service messages
                if msg.get('action'):
                    continue
                
                # Process message
                processed_msg = {
                    'id': msg.get('id'),
                    'conversation_message_id': msg.get('conversation_message_id'),
                    'from_id': msg.get('from_id'),
                    'text': msg.get('text', ''),
                    'date': msg.get('date'),
                    'attachments': get_attachments(vk_api, msg),
                    'fwd_messages': get_fwd_messages(vk_api, msg),
                    'reply_message': get_reply_message(msg),
                    'user_name': get_user_name(vk_api, msg)
                }
                
                batch_processed.append(processed_msg)
            
            all_processed_messages.extend(batch_processed)
            print(f"Processed {len(batch_processed)} messages in this batch (total: {len(all_processed_messages)})")
            
            # Check if we've reached the requested count
            if count and len(all_processed_messages) >= count:
                all_processed_messages = all_processed_messages[:count]
                print(f"Reached requested message count: {count}")
                break
            
            # Check if we got fewer messages than requested (end of conversation)
            if len(messages['items']) < batch_size:
                print("Reached end of conversation")
                break
            
            offset += batch_size
            
            # Small delay to avoid rate limiting
            await asyncio.sleep(0.5)
        
        print(f"Collected {len(all_processed_messages)} messages from VK")
        return all_processed_messages
        
    except Exception as e:
        print(f"Error collecting VK messages: {e}")
        return []


def format_vk_message_for_telegram(msg: Dict) -> str:
    """Format VK message for sending to Telegram."""
    time_str = current_time()
    msg_id = msg.get('conversation_message_id', msg.get('id', 'unknown'))
    user_name = msg.get('user_name', 'Unknown User')
    text = msg.get('text', '')
    
    # Base message format
    formatted_msg = f"{time_str} | #vkmsg{msg_id} | {user_name}: {text}"
    
    # Add forwarded messages
    fwd_messages = msg.get('fwd_messages')
    if fwd_messages:
        fwd_text = '\n\n'
        for f in fwd_messages:
            fwd_text += f"#vkmsg{f.get('id')} | {f.get('userName', 'Unknown')}: {f.get('body', '')}\n\n"
        formatted_msg += fwd_text
    
    # Add reply information
    reply_id = msg.get('reply_message')
    if reply_id:
        formatted_msg = f"В ответ на #vkmsg{reply_id}:\n\n{formatted_msg}"
    
    return formatted_msg


async def send_vk_message_to_telegram(tg_client, msg: Dict, destination_id: str, destination_topic_id: Optional[str] = None):
    """Send VK message to Telegram chat."""
    try:
        # Format message text
        formatted_text = format_vk_message_for_telegram(msg)
        
        # Send text message
        if formatted_text.strip():
            if destination_topic_id:
                await tg_client.send_message(
                    int(destination_id),
                    formatted_text,
                    reply_to=int(destination_topic_id)
                )
            else:
                await tg_client.send_message(int(destination_id), formatted_text)
        
        # Send attachments
        attachments = msg.get('attachments', [])
        if attachments:
            await send_vk_attachments_to_telegram(tg_client, attachments, destination_id, destination_topic_id)
        
        return True
        
    except Exception as e:
        print(f"Error sending VK message to Telegram: {e}")
        return False


async def send_vk_attachments_to_telegram(tg_client, attachments: List[Dict], destination_id: str, destination_topic_id: Optional[str] = None):
    """Send VK attachments to Telegram."""
    try:
        for attachment in attachments:
            att_type = attachment.get('type')
            link = attachment.get('link')
            
            if not link:
                continue
            
            if att_type in ['photo', 'sticker']:
                # Send as photo
                if destination_topic_id:
                    await tg_client.send_file(
                        int(destination_id),
                        link,
                        reply_to=int(destination_topic_id)
                    )
                else:
                    await tg_client.send_file(int(destination_id), link)
            
            elif att_type in ['doc', 'gif', 'audio_message']:
                # Send as document
                if destination_topic_id:
                    await tg_client.send_file(
                        int(destination_id),
                        link,
                        reply_to=int(destination_topic_id)
                    )
                else:
                    await tg_client.send_file(int(destination_id), link)
            
            elif att_type == 'other':
                # Send as text message
                if destination_topic_id:
                    await tg_client.send_message(
                        int(destination_id),
                        link,
                        reply_to=int(destination_topic_id)
                    )
                else:
                    await tg_client.send_message(int(destination_id), link)
            
            elif att_type == 'video':
                # Try to send as video, fallback to link
                try:
                    if destination_topic_id:
                        await tg_client.send_file(
                            int(destination_id),
                            link,
                            reply_to=int(destination_topic_id)
                        )
                    else:
                        await tg_client.send_file(int(destination_id), link)
                except Exception:
                    # Fallback to sending link as text
                    if destination_topic_id:
                        await tg_client.send_message(
                            int(destination_id),
                            f"Video: {link}",
                            reply_to=int(destination_topic_id)
                        )
                    else:
                        await tg_client.send_message(int(destination_id), f"Video: {link}")
            
            # Small delay between attachments
            await asyncio.sleep(0.5)
    
    except Exception as e:
        print(f"Error sending VK attachments to Telegram: {e}")


async def copy_vk_messages_to_telegram(vk_api, tg_client, vk_chat_id: str, telegram_chat_id: str, telegram_topic_id: Optional[str] = None, message_count: int = 200):
    """
    Main function to copy VK messages to Telegram.
    This implements the high-priority bulk copying feature.
    """
    print(f"Starting VK to Telegram message copying...")
    print(f"VK Chat: {vk_chat_id}")
    print(f"Telegram Chat: {telegram_chat_id}")
    if telegram_topic_id:
        print(f"Telegram Topic: {telegram_topic_id}")
    
    # Collect VK messages
    vk_messages = await collect_vk_messages(vk_api, vk_chat_id, message_count)
    
    if not vk_messages:
        print("No VK messages to copy")
        return False
    
    print(f"Found {len(vk_messages)} VK messages to copy")
    
    # Show preview of messages to be copied
    print("\nFirst few messages to be copied:")
    for msg in vk_messages[:min(3, len(vk_messages))]:
        text = msg.get('text', '[No text]')
        user_name = msg.get('user_name', 'Unknown')
        print(f"- {msg.get('conversation_message_id', 'unknown')}: {user_name}: {text[:50]}{'...' if len(text) > 50 else ''}")
    
    # Confirm before proceeding
    confirm = input(f"\nProceed with copying {len(vk_messages)} messages from VK to Telegram? (y/N): ").lower() == 'y'
    if not confirm:
        print("Operation cancelled.")
        return False
    
    # Copy messages
    success_count = 0
    error_count = 0
    
    print("Copying messages...")
    for i, msg in enumerate(vk_messages):
        try:
            success = await send_vk_message_to_telegram(tg_client, msg, telegram_chat_id, telegram_topic_id)
            if success:
                success_count += 1
            else:
                error_count += 1
            
            # Progress indicator
            if (i + 1) % 10 == 0:
                print(f"Progress: {i + 1}/{len(vk_messages)} messages processed")
            
            # Small delay to avoid rate limiting
            await asyncio.sleep(1)
            
        except Exception as e:
            print(f"Error copying message {msg.get('conversation_message_id', 'unknown')}: {e}")
            error_count += 1
    
    print(f"\nCopying completed!")
    print(f"Successfully copied: {success_count} messages")
    print(f"Errors: {error_count} messages")
    
    return success_count > 0
