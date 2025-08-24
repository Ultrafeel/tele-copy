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

from os import getenv, makedirs
import pickle
from sys import exit
from telethon.sessions.sqlite import PeerChannel, PeerChat
from telethon.tl.types import Message, MessageReplyHeader, InputPeerChannel
from telethon.tl.functions.messages import GetHistoryRequest, GetRepliesRequest
from utils.telegram.messages import collect_messages, handle_source_messages, forward_source_messages, filter_messages
from utils.telegram.chat import get_title, get_chat_ids, check_for_src_dst_id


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
# Source and destination config check with optional topic support
SOURCE_ID, DESTINATION_ID, SOURCE_TOPIC_ID, DESTINATION_TOPIC_ID = check_for_src_dst_id()






# Functions #
#--------------------------------------------------------------------------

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
    async def retry_failed_pins(tg_client):
        """
        Retry pinning messages that previously failed.
        
        Args:
            tg_client: Authenticated TelegramClient instance
            
        Returns:
            list: Updated list of failed pin attempts
        """
        try:
            with open("data/failed_pin_ids.pickle", "rb") as f:
                failed_pin_ids = pickle.load(f)
        except OSError:
            return []
            
        if not failed_pin_ids:
            return []
            
        print(f"Found {len(failed_pin_ids)} previously failed pin attempts. Retrying...")
        
        async def retry_pin_message(msg_info, max_retries=3):
            retry_count = 0
            base_delay = 5  # Start with 5 seconds delay
            
            while retry_count < max_retries:
                try:
                    # Get the message by ID
                    msg = await tg_client.get_messages(
                        entity=msg_info['chat_id'],
                        ids=msg_info['message_id']
                    )
                    
                    if not msg:
                        print(f"Message {msg_info['message_id']} not found in chat {msg_info['chat_id']}")
                        return False
                        
                    # Try to pin the message
                    await msg.pin(notify=False)
                    print(f"Successfully pinned message {msg_info['message_id']} in chat {msg_info['chat_id']}")
                    return True
                    
                except errors.FloodWaitError as e:
                    wait_time = e.seconds + 5  # Add some buffer time
                    print(f"Rate limited. Waiting {wait_time} seconds before retry {retry_count + 1}/{max_retries}...")
                    await asyncio.sleep(wait_time)
                    
                except Exception as e:
                    print(f"Error pinning message {msg_info['message_id']} (attempt {retry_count + 1}/{max_retries}): {e}")
                    await asyncio.sleep(base_delay * (2 ** retry_count))  # Exponential backoff
                    
                retry_count += 1
            
            print(f"Failed to pin message {msg_info['message_id']} after {max_retries} attempts")
            return False
        
        # Process all failed pins
        successful_pins = []
        for msg_info in failed_pin_ids[:]:  # Create a copy for safe iteration
            success = await retry_pin_message(msg_info)
            if success:
                successful_pins.append(msg_info)
        
        # Update and save the list of failed pins
        if successful_pins:
            failed_pin_ids = [m for m in failed_pin_ids if m not in successful_pins]
            print(f"Successfully pinned {len(successful_pins)} messages")
            makedirs("data", exist_ok=True)
            with open("data/failed_pin_ids.pickle", "wb") as f:
                pickle.dump(failed_pin_ids, f)
        
        return failed_pin_ids

    # Initialize Telegram client and process failed pins
    failed_pin_ids = []
    async with TelegramClient(phone, api_id, api_hash) as tg:
        # Start Client
        await tg.start(phone)
        
        # Process any previously failed pin attempts
        failed_pin_ids = await retry_failed_pins(tg)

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

        print("\nFirst few messages to be forwarded:")
        for msg in source_messages[:min(3, len(source_messages))]:
            text = getattr(msg, 'message', '[No text]')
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
            success, failed_pin_ids = await forward_source_messages(tg, messages_list=source_messages, drop_orig_author_ids=drop_author_ids)
            links = "Messages processed successfully" if success else "Some messages were not processed"
            links = [ 1, links]
            if failed_pin_ids:
                print(f"Warning: Failed to pin {len(failed_pin_ids)} messages. Saving detailed message info to 'data/failed_pin_ids.pickle'")
                print("Failed message details:")
                for msg_info in failed_pin_ids:
                    chat_id = msg_info['chat_id']
                    msg_id = msg_info['message_id']
                    topic_id = msg_info.get('topic_id')
                    if topic_id:
                        print(f"  - Message {msg_id} in chat {chat_id}, topic {topic_id}")
                    else:
                        print(f"  - Message {msg_id} in chat {chat_id}")
                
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
    asyncio.run(main())
