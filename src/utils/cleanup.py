import os
import shutil
import logging

logger = logging.getLogger(__name__)

def cleanup_files(*file_paths):
    """Safely delete files if they exist."""
    for path in file_paths:
        if path and os.path.exists(path):
            try:
                os.remove(path)
                logger.info(f"Deleted file: {path}")
            except Exception as e:
                logger.error(f"Failed to delete {path}: {e}")

def cleanup_directory(dir_path):
    """Safely delete a directory and its contents."""
    if dir_path and os.path.exists(dir_path):
        try:
            shutil.rmtree(dir_path)
            logger.info(f"Deleted directory: {dir_path}")
        except Exception as e:
            logger.error(f"Failed to delete directory {dir_path}: {e}")
