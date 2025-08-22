# Telegram Copy Messages Script

## What's the problem
You use Telegram to store stuff, e.g. notes to yourself, files, etc. Possibly you even use it together with another person to share notes, e.g. your grocery store list.

But: you created a group in the past, which now blocks you from editing the messages of yourself or the other person. You want to get rid of the group and use a much-cooler channel, but you refrain from copying all the content of the group by yourself.

This script is for you.

## What it does
This script copies messages from a source chat/topic to a destination chat/topic.

It will display the list of available chats/groups/channels first, and you can select source and destination.

It keeps a list of already-copied messages on file, so you can run it multiple times without copying everything again.

### Features
- Copy messages between chats, groups, and channels
- Support for copying to/from topics (threads) in supergroups
- Option to list available chats and their topics
- Preserves message formatting and media
- TODO:Skip already copied messages when re-running

## How to use
0. Clone this repository and cd into the corresponding directory:
    ```
    git clone git@github.com:rgiessmann/telegram-copy-messages.git
    cd telegram-copy-messages
    ```
1. Copy `.env.example` to `.env`.
    ```
    cp .env.example .env
    ```
2. Fill in your phone number in the `.env` file. Obtain `api_id` and `api_hash` from [this link](https://my.telegram.org/apps) and fill it inside `Telegram Configuration` section of the `.env` file.
    fill in the values:
    - `PHONE`: Your phone number with country code (e.g., `+1234567890`)
    - `API_ID` and `API_HASH`: Get these from [my.telegram.org](https://my.telegram.org/)
    - `SOURCE`: The chat ID you want to copy messages from
    - `DESTINATION`: The chat ID you want to copy messages to
    - `SOURCE_TOPIC_ID`: (Optional) The topic ID in the source chat (leave empty to use main chat)
    - `DESTINATION_TOPIC_ID`: (Optional) The topic ID in the destination chat (leave empty to use main chat)


3. Run the script via python:
    ```
    pip install -r requirements.txt
    python main.py
    ```
4. That is disabled : The script will show you a list of available chats. You can choose to list topics as well.
    Showing Ids in UI can be enabled in tg clients
5. Update the `.env` file with the correct `SOURCE`, `DESTINATION`, and optionally `SOURCE_TOPIC_ID` and `DESTINATION_TOPIC_ID`.

6. Run the script again to start copying messages.

### Finding Topic IDs
To find a topic ID:
1. Open the group in Telegram Desktop
2. Right-click on the topic and select "Copy Message Link"
3. The topic ID is the last number in the URL (after the last `_`)

Example: For a link like `https://t.me/c/123456789/123/456`, the topic ID is `456`

## Inspired by
Kudos to https://github.com/radinshayanfar/TGCopyBot/ and https://github.com/alexander-akhmetov/python-telegram/blob/master/examples/ !
