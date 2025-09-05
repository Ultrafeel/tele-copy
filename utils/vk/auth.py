"""VK authentication utilities for tele-copy project."""

import vk_api
from os import getenv
from typing import Optional


def auth_handler():
    """Handle two-factor authentication for VK."""
    key = input("Enter authentication code: ")
    remember_device = True
    return key, remember_device


def captcha_handler(captcha):
    """Handle captcha for VK authentication."""
    key = input(f"Enter Captcha {captcha.get_url()}: ").strip()
    return captcha.try_again(key)


def init_vk_session() -> Optional[vk_api.VkApi]:
    """Initialize VK session using environment variables."""
    login = getenv('VK_LOGIN')
    password = getenv('VK_PASSWORD')
    app_id = getenv('VK_APP_ID', '2685278')
    
    if not login or not password:
        print("VK_LOGIN and VK_PASSWORD must be set in environment variables")
        return None
    
    print(f"Logging in to VK as: {login}")
    
    # Configure proxy if needed
    if getenv('VK_USE_PROXY', 'false').lower() == 'true':
        proxy_config = {
            'type': getenv('VK_PROXY_TYPE', 'socks5'),
            'host': getenv('VK_PROXY_HOST', 'localhost'),
            'port': int(getenv('VK_PROXY_PORT', '9150')),
            'user': getenv('VK_PROXY_USER', ''),
            'password': getenv('VK_PROXY_PASSWORD', '')
        }
    else:
        proxy_config = None
    
    try:
        vk_session = vk_api.VkApi(
            login, 
            password, 
            app_id=int(app_id),
            auth_handler=auth_handler,
            captcha_handler=captcha_handler
        )
        
        vk_session.auth()
        print("Successfully logged in to VK!")
        return vk_session
        
    except vk_api.AuthError as error_msg:
        print(f"VK authentication error: {error_msg}")
        return None
    except Exception as e:
        print(f"Error initializing VK session: {e}")
        return None


def get_vk_api(vk_session: vk_api.VkApi):
    """Get VK API object from session."""
    return vk_session.get_api()
