from dotenv import load_dotenv, dotenv_values
import os
import sys
import shutil
import time
import logging
import socket
from pathlib import Path
from typing import Dict, Set
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


class FileHandler(FileSystemEventHandler):
    """Handles file system events and copies files based on configured rules"""

    def __init__(
        self,
        source_folder: str,
        destination_folder: str,
        hostname: str,
        extension: Set[str],
        rules: Dict[str, str],
    ):
        self.source_folder = Path(source_folder)
        self.destination_folder = Path(destination_folder)
        self.hostname = hostname
        self.extension = extension
        self.rules = rules

        # Track recently processed files to avoid duplicate events
        self._recently_processed = {}
        self._debounce_time = 1.0  # seconds

        # Add the hostname to the destination folder name
        folder_name = self.source_folder.absolute().stem
        if self.hostname.lower() == "local":
            folder_name += f" ({socket.gethostname()})"
        elif self.hostname.lower() == "none":
            pass
        else:
            folder_name += f" ({self.hostname})"
        self.destination_folder = self.destination_folder / folder_name

        # Create destination folder if it doesn't exist
        self.destination_folder.mkdir(parents=True, exist_ok=True)

        logger.info("File Monitor initialized:")
        info_source = f"  Source: {self.source_folder.as_posix()}"
        info_destination = f"  Destination: {self.destination_folder.as_posix()}"
        if not self.source_folder.is_absolute():
            info_source += f" ({self.source_folder.absolute().as_posix()})"
        if not self.destination_folder.is_absolute():
            info_destination += f" ({self.destination_folder.absolute().as_posix()})"
        logger.info(info_source)
        logger.info(info_destination)

    def is_monitored(self, file_path: str) -> bool:
        """Check if the file is on the whitelist for monitoring"""
        extension = Path(file_path).suffix.lower().strip(".")

        if extension == "":
            return "*" in self.extension
        return extension in self.extension or "*" in self.extension

    def _should_process(self, file_path: str) -> bool:
        """Check if file should be processed (debouncing duplicate events)"""
        current_time = time.time()
        last_processed = self._recently_processed.get(file_path, 0)

        if current_time - last_processed < self._debounce_time:
            return False

        self._recently_processed[file_path] = current_time

        # Clean up old entries (keep only last 100)
        if len(self._recently_processed) > 100:
            cutoff_time = current_time - self._debounce_time * 2
            self._recently_processed = {
                k: v for k, v in self._recently_processed.items() if v > cutoff_time
            }

        return True

    def on_modified(self, event):
        if not event.is_directory and self.is_monitored(event.src_path):
            if self._should_process(event.src_path):
                logger.info(f"File modified: {Path(event.src_path).name}")
                self.copy_file(event.src_path)

    def on_created(self, event):
        if not event.is_directory and self.is_monitored(event.src_path):
            if self._should_process(event.src_path):
                logger.info(f"File created: {Path(event.src_path).name}")
                self.copy_file(event.src_path)

    def copy_file(self, src_path: str):
        """Copy file from source to destination with optional filename truncation"""
        try:
            src_path = Path(src_path)

            # Wait briefly to ensure file write is complete
            time.sleep(0.1)

            # Verify file still exists and is accessible
            if not src_path.exists():
                logger.warning(f"File no longer exists: {src_path}")
                return

            # Maintain relative folder structure from source
            relative_path = src_path.relative_to(self.source_folder)
            dest_dir = self.destination_folder / relative_path.parent

            # Create destination subdirectories if needed
            dest_dir.mkdir(parents=True, exist_ok=True)

            # Extract the filename and apply truncation rules if applicable
            extension = src_path.suffix.strip(".").lower()
            if extension in self.rules:
                try:
                    start, end = map(int, self.rules[extension].split(":"))
                    # Handle negative indices and bounds checking
                    stem = src_path.stem
                    # Use Python's slice notation which handles negative indices correctly
                    if end < 0:
                        filename = stem[start:end] + "." + extension
                    else:
                        filename = stem[start:end] + "." + extension
                except (ValueError, IndexError) as e:
                    logger.warning(
                        f"Invalid rule for {extension}: {self.rules[extension]}, using original name"
                    )
                    filename = src_path.name
            else:
                filename = src_path.name

            final_dest_path = dest_dir / filename

            # Copy the file with metadata preservation
            shutil.copy2(src_path, final_dest_path)

            # Get file size for logging
            file_size = src_path.stat().st_size
            file_size_str = self._format_file_size(file_size)

            log_message = (
                f"✓ Copied: src/'{relative_path.as_posix()}' ({file_size_str}) -> "
                f"dst/'{relative_path.parent.as_posix()}/{filename}'"
            )
            if filename != src_path.name:
                log_message += " [RENAMED]"

            logger.info(log_message)

        except PermissionError as e:
            logger.error(f"✗ Permission denied copying {src_path}: {e}")
        except OSError as e:
            logger.error(f"✗ OS error copying {src_path}: {e}")
        except Exception as e:
            logger.error(f"✗ Unexpected error copying {src_path}: {e}", exc_info=True)

    @staticmethod
    def _format_file_size(size_bytes: int) -> str:
        """Format file size in human-readable format"""
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} PB"


def validate_config(
    source_folder: str,
    destination_folder: str,
    monitor_extension: str,
    hostname: str,
) -> bool:
    """Validate configuration parameters"""
    errors = []

    if not source_folder:
        errors.append("PATH_SRC environment variable is not set")

    if not destination_folder:
        errors.append("PATH_DST environment variable is not set")

    if not monitor_extension:
        errors.append("EXTENSION environment variable is not set")

    if not hostname:
        errors.append("HOSTNAME environment variable is not set")

    if errors:
        for error in errors:
            logger.error(error)
        return False

    return True


def monitor_files(
    source_folder: str,
    destination_folder: str,
    hostname: str,
    monitor_extension: Set[str],
    rules: Dict[str, str],
):
    """
    Monitor source_folder for file changes and copy them to destination_folder

    Args:
        source_folder: Path to monitor for changes
        destination_folder: Path to copy files to
        hostname: Create folder on destination with optional hostname
        monitor_extension: Set of file extensions to monitor (or {'*'} for all)
        rules: Dictionary mapping file extensions to truncation rules (format: "start:end")
    """
    # Validate source folder exists
    source_path = Path(source_folder)
    if not source_path.exists():
        logger.error(f"Source folder '{source_folder}' does not exist")
        return False

    if not source_path.is_dir():
        logger.error(f"'{source_folder}' is not a directory")
        return False

    event_handler = FileHandler(
        source_folder, destination_folder, hostname, monitor_extension, rules
    )
    observer = Observer()
    observer.schedule(event_handler, str(source_path), recursive=True)

    observer.start()
    logger.info(
        f"🔍 Monitoring files in '{event_handler.source_folder.absolute().as_posix()}'"
    )
    logger.info(
        f"📁 Files will be copied to '{event_handler.destination_folder.absolute().as_posix()}'"
    )

    if "*" in monitor_extension:
        logger.info("📝 All files will be processed")
    else:
        logger.info(
            f"📝 Only files with extensions: {', '.join(sorted(monitor_extension))}"
        )

    if rules:
        logger.info(f"🔍 Truncation rules applied: {rules}")
    else:
        logger.info("🔍 No truncation rules configured")

    logger.info("🔄 Monitoring subdirectories recursively")
    logger.info("Press Ctrl+C to stop monitoring")

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        observer.stop()
        logger.info("🛑 Stopping file monitor...")

    observer.join()
    logger.info("Monitor stopped.")
    return True


def parse_extension_list(extension_str: str) -> Set[str]:
    """Parse comma-separated extension list into a set of lowercase extensions"""
    if not extension_str:
        return set()

    extensions = {s.strip().lower() for s in extension_str.split(",") if s.strip()}
    return extensions


def prompt_for_config() -> Dict[str, str]:
    """
    Interactively prompt user for configuration parameters
    Returns a dictionary with all required configuration values
    """
    print("\n" + "=" * 70)
    print("  Sync Folder Configuration")
    print("=" * 70)
    print("\nNo .env file found or configuration is incomplete.")
    print("Please provide the following configuration parameters:\n")

    config = {}

    # Prompt for source folder
    while True:
        source = input("Source folder path (to monitor): ").strip()
        if not source:
            print("  ❌ Source folder cannot be empty. Please try again.")
            continue

        source_path = Path(source)
        if not source_path.exists():
            create = (
                input(f"  ⚠️  Path '{source}' does not exist. Create it? (y/n): ")
                .strip()
                .lower()
            )
            if create == "y":
                try:
                    source_path.mkdir(parents=True, exist_ok=True)
                    print(f"  ✓ Created directory: {source}")
                    break
                except Exception as e:
                    print(f"  ❌ Failed to create directory: {e}")
                    continue
            else:
                print("  ❌ Please provide an existing directory.")
                continue
        elif not source_path.is_dir():
            print(
                f"  ❌ '{source}' is not a directory. Please provide a valid directory path."
            )
            continue
        else:
            print(f"  ✓ Source folder: {source_path.absolute()}")
            break

    config["PATH_SRC"] = str(source_path.absolute())

    # Prompt for destination folder
    while True:
        destination = input(
            "\nDestination folder path (where files will be copied): "
        ).strip()
        if not destination:
            print("  ❌ Destination folder cannot be empty. Please try again.")
            continue

        dest_path = Path(destination)
        if not dest_path.exists():
            create = (
                input(f"  ⚠️  Path '{destination}' does not exist. Create it? (y/n): ")
                .strip()
                .lower()
            )
            if create == "y":
                try:
                    dest_path.mkdir(parents=True, exist_ok=True)
                    print(f"  ✓ Created directory: {destination}")
                    break
                except Exception as e:
                    print(f"  ❌ Failed to create directory: {e}")
                    continue
            else:
                print("  ❌ Please provide an existing directory.")
                continue
        elif not dest_path.is_dir():
            print(
                f"  ❌ '{destination}' is not a directory. Please provide a valid directory path."
            )
            continue
        else:
            print(f"  ✓ Destination folder: {dest_path.absolute()}")
            break

    config["PATH_DST"] = str(dest_path.absolute())

    # Prompt for file extensions
    print("\nFile extensions to monitor:")
    print("  Examples: txt,pdf,docx  or  *  (for all files)")
    while True:
        extensions = input("Extensions (comma-separated or * for all): ").strip()
        if not extensions:
            print("  ❌ At least one extension or * is required. Please try again.")
            continue

        # Validate extensions
        if extensions != "*" and not all(s.strip() for s in extensions.split(",")):
            print(
                "  ❌ Invalid format. Use comma-separated extensions like: txt,pdf,docx"
            )
            continue

        print(f"  ✓ Will monitor: {extensions}")
        break

    config["EXTENSION"] = extensions

    # Prompt for hostname
    print("\nHostname configuration:")
    print("  - 'local': Use computer's hostname")
    print("  - 'none': Don't add hostname to folder")
    print("  - Or enter a custom name")
    while True:
        hostname = input("Hostname (local/none/custom): ").strip()
        if not hostname:
            print(
                "  ❌ Hostname cannot be empty. Use 'none' if you don't want a hostname."
            )
            continue

        if hostname.lower() in ["local", "none"]:
            print(f"  ✓ Hostname mode: {hostname}")
        else:
            print(f"  ✓ Custom hostname: {hostname}")
        break

    config["HOSTNAME"] = hostname

    # Optional: Prompt for truncation rules
    print("\nOptional: Filename truncation rules")
    print("  Format: extension=start:end  (e.g., txt=0:10 to keep first 10 characters)")
    print("  Leave empty to skip, or enter rules separated by semicolons")
    print("  Example: txt=0:10;pdf=5:15")

    truncation = input("Truncation rules (optional, press Enter to skip): ").strip()
    if truncation:
        # Parse truncation rules
        for rule in truncation.split(";"):
            rule = rule.strip()
            if "=" in rule:
                ext, range_str = rule.split("=", 1)
                ext = ext.strip().lower()
                config[ext.upper()] = range_str.strip()
                print(f"  ✓ Rule added: {ext} = {range_str.strip()}")

    # Ask if user wants to save configuration
    print("\n" + "-" * 70)
    save = (
        input("\nSave this configuration to .env file for future use? (y/n): ")
        .strip()
        .lower()
    )
    if save == "y":
        try:
            with open(".env", "w") as f:
                f.write("# Sync Folder Configuration\n")
                f.write(f"# Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                f.write("# Required settings\n")
                f.write(f"PATH_SRC={config['PATH_SRC']}\n")
                f.write(f"PATH_DST={config['PATH_DST']}\n")
                f.write(f"EXTENSION={config['EXTENSION']}\n")
                f.write(f"HOSTNAME={config['HOSTNAME']}\n")

                # Add truncation rules if any
                truncation_rules = {
                    k: v
                    for k, v in config.items()
                    if k not in ["PATH_SRC", "PATH_DST", "EXTENSION", "HOSTNAME"]
                }
                if truncation_rules:
                    f.write("\n# Truncation rules\n")
                    for key, value in truncation_rules.items():
                        f.write(f"{key}={value}\n")

            print(f"  ✓ Configuration saved to .env file")
        except Exception as e:
            print(f"  ⚠️  Warning: Could not save .env file: {e}")
            print("  Configuration will be used for this session only.")

    print("\n" + "=" * 70)
    print("  Configuration Complete!")
    print("=" * 70 + "\n")

    return config


def load_or_prompt_config() -> Dict[str, str]:
    """
    Load configuration from .env file or prompt user interactively
    Returns a dictionary with all configuration values
    """
    # Try to load from .env
    source_folder = os.getenv("PATH_SRC")
    destination_folder = os.getenv("PATH_DST")
    monitor_extension_str = os.getenv("EXTENSION")
    hostname = os.getenv("HOSTNAME")

    # Check if all required parameters are present
    if all([source_folder, destination_folder, monitor_extension_str, hostname]):
        # All parameters loaded successfully from .env
        config = {
            "PATH_SRC": source_folder,
            "PATH_DST": destination_folder,
            "EXTENSION": monitor_extension_str,
            "HOSTNAME": hostname,
        }

        # Load any truncation rules
        exclude_keys = {"EXTENSION", "PATH_SRC", "PATH_DST", "HOSTNAME"}
        for key in dotenv_values(".env").keys():
            if key not in exclude_keys:
                value = os.getenv(key)
                if value:
                    config[key] = value

        logger.info("Configuration loaded from .env file")
        return config
    else:
        # Missing parameters, prompt user
        return prompt_for_config()


if __name__ == "__main__":
    # Load configuration from .env file or prompt user
    config = load_or_prompt_config()

    # Extract required parameters
    source_folder = config.get("PATH_SRC")
    destination_folder = config.get("PATH_DST")
    monitor_extension_str = config.get("EXTENSION")
    hostname = config.get("HOSTNAME")

    # Validate required configuration
    if not validate_config(
        source_folder, destination_folder, monitor_extension_str, hostname
    ):
        logger.error("Configuration validation failed. Please check your settings.")
        sys.exit(1)

    # Parse extension list
    monitor_extension = parse_extension_list(monitor_extension_str)

    if not monitor_extension:
        logger.error("No file extensions configured to monitor")
        sys.exit(1)

    # Load the truncation rules for specific file extensions
    exclude_keys = {"EXTENSION", "PATH_SRC", "PATH_DST", "HOSTNAME"}
    rules = {
        key.lower(): value for key, value in config.items() if key not in exclude_keys
    }

    # Run the monitor service
    success = monitor_files(
        source_folder, destination_folder, hostname, monitor_extension, rules
    )
    sys.exit(0 if success else 1)
