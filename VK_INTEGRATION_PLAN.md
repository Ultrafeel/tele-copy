# VK Message Copying Feature Integration Plan

## Overview

This document outlines the integration of VK (VKontakte) message copying functionality into the existing tele-copy project. The feature will enable copying messages from VK conversations to Telegram chats, similar to the existing Telegram-to-Telegram copying functionality.

## Feature Description

### Current State
The tele-copy project currently supports:
- Copying messages between Telegram chats
- Environment-based configuration using `.env` files
- Message forwarding with optional author filtering
- Topic/thread support
- Retry mechanisms for failed operations

### Proposed VK Integration
The VK integration will add:
- **VK to Telegram message copying**: Copy messages from VK conversations to Telegram chats. Especially all the existing of a public or  a group - this is high priority.
- **Attachment support**: Handle VK attachments (photos, documents, stickers, videos, audio)
- **Real-time monitoring**: this goal is low priority. Monitor VK conversations for new messages
- **Event handling**: this goal is low priority. Process VK chat events (user joins/leaves, title changes, etc.)
- **Bidirectional support**: this goal is low priority. Optional Telegram to VK message forwarding

## Architecture Analysis

### VK-bot Project Structure
- **Configuration**: Uses hardcoded config.py with setCell/getCell methods
- **VK Integration**: Uses vk_api library for VK API interactions
- **Message Processing**: Handles various VK message types and attachments
- **Threading**: Separate threads for VK and Telegram monitoring

### Tele-copy Project Structure
- **Configuration**: Uses environment variables with python-dotenv
- **Telegram Integration**: Uses Telethon library
- **Modular Design**: Utility modules in `utils/telegram/`
- **Async/Await**: Modern async programming patterns

## Implementation Plan

### Phase 1: Configuration Migration
Port VK configuration options from the VK-bot project to use environment variables (see below).
It can be set in the .env file or as environment variables. .env.example file is provided for reference.

#### New Environment Variables
```env
# VK Authentication
VK_LOGIN=your_vk_phone_or_email
VK_PASSWORD=your_vk_password
VK_APP_ID=2685278

# VK Behavior Settings
VK_ADD_FRIENDS=false
VK_MARK_AS_READ=false
VK_SEND_NAME_TO_TELEGRAM=true

# VK Sticker Settings
VK_ENABLE_STICKERS=true
VK_ALBUM_ID=your_album_id
VK_DELETE_STICKERS=true
VK_STICKER_SCALE=true
VK_STICKER_SIZE=200

# VK Source and Destination
VK_SOURCE_CHAT_ID=
VK_DESTINATION_TELEGRAM_ID=

# VK Proxy Settings (optional)
VK_USE_PROXY=false
VK_PROXY_TYPE=socks5
VK_PROXY_HOST=localhost
VK_PROXY_PORT=9150
VK_PROXY_USER=
VK_PROXY_PASSWORD=
```

### Phase 2: VK Utility Modules
Create new utility modules following the existing project structure:

#### `utils/vk/auth.py`
- VK authentication handling
- Session management
- 2FA and captcha handlers

#### `utils/vk/messages.py`
- VK message collection and processing
- Attachment handling
- Forward message processing
- Event processing

#### `utils/vk/chat.py`
- VK chat entity management
- Chat ID resolution
- User information retrieval

### Phase 3: Core Integration
Modify the main application to support VK:

#### `main.py` Updates
- Add VK client initialization
- Implement VK message monitoring
- Integrate VK-to-Telegram message copying
- Add command-line options for VK mode

#### New VK-specific Functions
- `collect_vk_messages()`: Fetch messages from VK conversations
- `handle_vk_messages()`: Process and copy VK messages to Telegram
- `monitor_vk_conversations()`: Real-time VK message monitoring

### Phase 4: Advanced Features
#### Attachment Processing
- Photo handling with size optimization
- Document and file transfers
- Sticker conversion and upload
- Video processing with direct link extraction
- Audio message handling

#### Event Processing
- Chat title updates
- User join/leave events
- Message pinning/unpinning
- Photo updates

#### Bidirectional Support
- Optional Telegram-to-VK forwarding
- Message threading and replies
- Cross-platform user identification

## Technical Implementation Details

### Dependencies
Add to `requirements.txt`:
```
vk_api>=11.9.9
Pillow>=8.0.0
```

### VK API Integration
- Use `vk_api` library for VK interactions
- Implement proper error handling and rate limiting
- Handle VK API authentication flows

### Message Format Conversion
- Convert VK message format to Telegram-compatible format
- Handle VK-specific features (conversations, local IDs)
- Preserve message metadata and timestamps

### Attachment Handling
- Download VK attachments to temporary storage
- Convert formats when necessary (WebP to PNG for stickers)
- Upload to Telegram with appropriate media types

### Configuration Management
- Extend existing environment variable system
- Maintain backward compatibility
- Add validation for VK-specific settings

## File Structure Changes

```
tele-copy/
├── utils/
│   ├── telegram/
│   │   ├── chat.py
│   │   └── messages.py
│   └── vk/                    # New VK utilities
│       ├── __init__.py
│       ├── auth.py
│       ├── chat.py
│       └── messages.py
├── data/                      # Existing data directory
├── main.py                    # Updated with VK support
├── requirements.txt           # Updated with VK dependencies
├── .env.example              # Updated with VK variables
└── VK_INTEGRATION_PLAN.md    # This document
```

## Usage Examples

### VK to Telegram Copying
```bash
# Set environment variables
VK_LOGIN=+1234567890
VK_PASSWORD=your_password
VK_SOURCE_CHAT_ID=123456789
DESTINATION=-1001234567890

# Run the application
python main.py --mode vk-to-telegram
```

### Bidirectional Mode
```bash
# Enable both directions
python main.py --mode bidirectional
```

## Migration Strategy

### From VK-bot Project
1. **Configuration Migration**: Convert hardcoded config to environment variables
2. **Code Adaptation**: Adapt VK-bot functions to async/await patterns
3. **Integration**: Merge VK functionality into tele-copy architecture
4. **Testing**: Ensure compatibility with existing Telegram functionality

### Backward Compatibility
- Maintain existing Telegram-only functionality
- Add VK features as optional extensions
- Preserve existing command-line interface

## Security Considerations

### Credential Management
- Store VK credentials in environment variables
- Support for encrypted credential storage
- Secure session file handling

### API Rate Limiting
- Implement proper VK API rate limiting
- Handle API errors gracefully
- Retry mechanisms for failed requests

## Testing Strategy

### Unit Tests
- VK authentication functions
- Message processing utilities
- Attachment handling

### Integration Tests
- VK-to-Telegram message flow
- Attachment transfer
- Error handling scenarios

### Manual Testing
- Real VK conversation monitoring
- Various attachment types
- Edge cases and error conditions

## Future Enhancements

### Advanced Features
- Message search and filtering
- Bulk message import
- Custom message formatting
- Advanced attachment processing

### Performance Optimizations
- Concurrent message processing
- Efficient attachment caching
- Database integration for message tracking

### User Interface
- Web-based configuration interface
- Real-time monitoring dashboard
- Statistics and analytics

## Conclusion

This integration will transform the tele-copy project into a comprehensive cross-platform message copying solution, supporting both Telegram-to-Telegram and VK-to-Telegram workflows while maintaining the existing architecture and design principles.
