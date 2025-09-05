# MIT License
#
# Copyright (c) 2023 Robert Giessmann
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

#tele-copy project

from os import getenv, makedirs
import pickle
from sys import exit
from telethon.sessions.sqlite import PeerChannel, PeerChat
from telethon.tl.types import Message, MessageReplyHeader, InputPeerChannel
from telethon.tl.functions.messages import GetHistoryRequest, GetRepliesRequest
from utils.telegram.messages import collect_messages, handle_source_messages, forward_source_messages, retry_pin_message, filter_messages
from utils.telegram.chat import get_title, get_chat_ids, check_for_src_dst_id
from utils.vk.auth import init_vk_session, get_vk_api
from utils.vk.messages import copy_vk_messages_to_telegram
from utils.vk.chat import get_vk_chat_info, list_vk_conversations, resolve_vk_chat_id
from telethon import errors


import threading
import asyncio

from dotenv import load_dotenv, find_dotenv
from telethon.sync import TelegramClient, events



# Environment Variables Configuration #
#---------------------------------------------------------------------------------
load_dotenv(find_dotenv())
phone = getenv("PHONE", None)
api_id = getenv("API_ID", None)
api_hash = getenv("API_HASH", None)

# Check if VK mode is enabled
vk_mode = getenv("VK_MODE", "false").lower() == "true"
vk_source_chat_id = getenv("VK_SOURCE_CHAT_ID", None)
vk_destination_telegram_id = getenv("VK_DESTINATION_TELEGRAM_ID", None)

# Source and destination config check with optional topic support
if not vk_mode:
    SOURCE_ID, DESTINATION_ID, SOURCE_TOPIC_ID, DESTINATION_TOPIC_ID = check_for_src_dst_id()
else:
    # For VK mode, we need different validation
    if not vk_source_chat_id or not vk_destination_telegram_id:
        print("\nError: For VK mode, please set VK_SOURCE_CHAT_ID and VK_DESTINATION_TELEGRAM_ID in .env file")
        exit(1)
    SOURCE_ID = None
    DESTINATION_ID = int(vk_destination_telegram_id)
    SOURCE_TOPIC_ID = None
    DESTINATION_TOPIC_ID = getenv("DESTINATION_TOPIC_ID", None)
    DESTINATION_TOPIC_ID = int(DESTINATION_TOPIC_ID) if DESTINATION_TOPIC_ID else None






# Functions #
#--------------------------------------------------------------------------

# VK to Telegram copying function
async def vk_to_telegram_main():
    """Main function for VK to Telegram message copying."""
    print("=== VK to Telegram Message Copier ===")
    print(f"VK Source: {vk_source_chat_id}")
    print(f"Telegram Destination: {vk_destination_telegram_id}")
    if DESTINATION_TOPIC_ID:
        print(f"Telegram Topic: {DESTINATION_TOPIC_ID}")
    print("===================================\n")
    
    # Initialize VK session
    print("Initializing VK session...")
    vk_session = init_vk_session()
    if not vk_session:
        print("Failed to initialize VK session")
        return
    
    vk_api = get_vk_api(vk_session)
    
    # Get VK chat info
    vk_chat_info = get_vk_chat_info(vk_api, vk_source_chat_id)
    print(f"VK Chat: {vk_chat_info['title']} (Type: {vk_chat_info['type']})")
    
    # Initialize Telegram client
    print("Initializing Telegram client...")
    async with TelegramClient(phone, api_id, api_hash) as tg:
        await tg.start(phone)
        
        # Get Telegram destination info
        try:
            dst_entity = await tg.get_entity(int(vk_destination_telegram_id))
            dst_title = get_title(dst_entity)
            print(f"Telegram Destination: {dst_title}")
        except Exception as e:
            print(f"Error getting Telegram destination entity: {e}")
            return
        
        # Get message count from user
        try:
            message_count = int(input("\nHow many messages to copy? (default: 200): ") or "200")
        except ValueError:
            message_count = 200
        
        # Copy messages from VK to Telegram
        success = await copy_vk_messages_to_telegram(
            vk_api=vk_api,
            tg_client=tg,
            vk_chat_id=vk_source_chat_id,
            telegram_chat_id=vk_destination_telegram_id,
            telegram_topic_id=str(DESTINATION_TOPIC_ID) if DESTINATION_TOPIC_ID else None,
            message_count=message_count
        )
        
        if success:
            print("\n✅ VK to Telegram copying completed successfully!")
        else:
            print("\n❌ VK to Telegram copying failed or was cancelled.")


#Main function
async def main():

    src_chat_id = SOURCE_ID
    dst_chat_id = DESTINATION_ID

    ## Keeping track of previous or already sent messages
    try:
        with open("data/message_copy_dict.pickle", "rb") as f:
            message_copy_dict = pickle.load(f)
    except OSError:
        message_copy_dict = dict()
    # Load previously failed pin attempts
    try:
        with open("data/failed_pin_ids.pickle", "rb") as f:
            failed_pin_ids = pickle.load(f)
    except OSError:
        failed_pin_ids = []

    async with TelegramClient(phone, api_id, api_hash) as tg:
        # Start Client
        await tg.start(phone)
            
        # Process any previously failed pin attempts
        if failed_pin_ids:
            print(f"Found {len(failed_pin_ids)} previously failed pin attempts. Retrying...")
            
             
            # Process all failed pins
            successful_pins = []
            for msg_info in failed_pin_ids[:]:  # Create a copy for safe iteration
                success = await retry_pin_message(tg, msg_info)
                if success:
                    successful_pins.append(msg_info)
            
            # Remove successfully pinned messages from the failed list
            if successful_pins:
                failed_pin_ids = [m for m in failed_pin_ids if m not in successful_pins]
                print(f"Successfully pinned {len(successful_pins)} messages")
                # Save the updated list of failed pins
                makedirs("data", exist_ok=True)
                with open("data/failed_pin_ids.pickle", "wb") as f:
                    pickle.dump(failed_pin_ids, f)

        # Get chats
        # chat_ids = await get_chat_ids(tg)

        try:
            #Get Source and Destination Chat entity
            src_entity =await tg.get_entity(src_chat_id)
            dst_entity =await tg.get_entity(dst_chat_id)
        except Exception as e:
            print()
            print("An Error occcured getting source or destination entity!")
            print("-----------------------------")
            print(f"Error: {e}")
            exit(0)
        src_title = get_title(src_entity)
        dst_title = get_title(dst_entity)
        print(f'Retrieved Entities: \nSource-->{src_title} \n Destination --> {dst_title}')
        print()

        print("\n=== Telegram Message Copier ===")
        print(f"Source: {SOURCE_ID}" + (f" (Topic: {SOURCE_TOPIC_ID})" if SOURCE_TOPIC_ID else ""))
        print(f"Destination: {DESTINATION_ID}" + (f" (Topic: {DESTINATION_TOPIC_ID})" if DESTINATION_TOPIC_ID else ""))
        print("===========================\n")

        # List available chats if needed
        list_chats = False #input("List available chats? (y/N): ").lower() == 'y'
        if list_chats:
            show_topics = input("Show topics? (y/N): ").lower() == 'y'
            await get_chat_ids(tg, show_topics=show_topics)
            input("\nPress Enter to continue...")

        # Fetch messages from source and destination
        print("\nFetching messages...")
        source_messages = await collect_messages(tg, src_chat_id, SOURCE_TOPIC_ID)
        print(f"Got: {len(source_messages) if source_messages else 0} messages from source chat")

        print()

        if not source_messages:
            print("No messages found in source chat or error occurred while fetching messages.")
            return

        print("First few messages to be forwarded (oldest first):")
        for msg in reversed(source_messages[-min(3, len(source_messages)):]):
            text = getattr(msg, 'message', '[No text]')
            if text is None:
                text = f"[No text] {type(msg)}"
            print(f"- {msg.id}: {text[:100]}{'...' if len(text) > 100 else ''}")

        # Confirm before proceeding
        confirm = input(f"\nProceed with forwarding {len(source_messages)} messages? (y/N): ").lower() == 'y'
        if not confirm:
            print("Operation cancelled.")
            return

        print("Processing...")
        if getenv("FORWARD_MESSAGES", None) == "true":
            drop_author_ids_str = getenv("DROP_ORIG_AUTHOR_IDS")
            drop_author_ids = [int(id_str) for id_str in drop_author_ids_str.split(",")] if drop_author_ids_str else None
            
            success, failed_pin_ids2 = await forward_source_messages(tg, messages_list=source_messages, drop_orig_author_ids=drop_author_ids)
            links = "Messages processed successfully" if success else "Some messages were not processed"
            links = [ 1, links]
            if failed_pin_ids2:
                print(f"Warning: Failed to pin {len(failed_pin_ids2)} messages. Saving detailed message info to 'data/failed_pin_ids.pickle'")
                print("Failed message details:")
                for msg_info in failed_pin_ids:
                    chat_id = msg_info['chat_id']
                    msg_id = msg_info['message_id']
                    topic_id = msg_info.get('topic_id')
                    if topic_id:
                        print(f"  - Message {msg_id} in chat {chat_id}, topic {topic_id}")
                    else:
                        print(f"  - Message {msg_id} in chat {chat_id}")
                
                failed_pin_ids.extend(failed_pin_ids2)
                makedirs("data", exist_ok=True)
                with open("data/failed_pin_ids.pickle", "wb") as f:
                    pickle.dump(failed_pin_ids, f)
        else:
            links = await handle_source_messages(tg, messages_list=source_messages)

        print("...done.")
        print(f"Source to Destination Message ID Links ----> {links}")
        # message_copy_dict.update(links)
        # makedirs("data",exist_ok=True)
        # with open("data/message_copy_dict.pickle", "wb") as f:
        #     pickle.dump(message_copy_dict, f)




if __name__ == "__main__":
    if vk_mode:
        asyncio.run(vk_to_telegram_main())
    else:
        asyncio.run(main())
