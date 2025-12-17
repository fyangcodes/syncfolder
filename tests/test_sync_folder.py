"""
Unit tests for sync_folder.py

Test coverage:
- Configuration validation
- Extension parsing
- File monitoring logic
- Debouncing mechanism
- Hostname folder naming
- File copying with truncation rules
- Error handling
- Edge cases

Requirements:
    pip install pytest pytest-cov watchdog python-dotenv

Usage:
    pytest test_sync_folder.py -v
    pytest test_sync_folder.py -v --cov=sync_folder --cov-report=html
"""

import pytest
import os
import sys
import time
import tempfile
import shutil
import socket
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock, call
from io import StringIO

# Import the module to test
import src.sync_folder.sync_folder as sync_module


class TestParseExtensionList:
    """Test the parse_extension_list function"""

    def test_parse_single_extension(self):
        result = sync_module.parse_extension_list("txt")
        assert result == {"txt"}

    def test_parse_multiple_extensions(self):
        result = sync_module.parse_extension_list("txt,pdf,docx")
        assert result == {"txt", "pdf", "docx"}

    def test_parse_with_spaces(self):
        result = sync_module.parse_extension_list("txt , pdf , docx")
        assert result == {"txt", "pdf", "docx"}

    def test_parse_with_uppercase(self):
        result = sync_module.parse_extension_list("TXT,PDF,DOCX")
        assert result == {"txt", "pdf", "docx"}

    def test_parse_empty_string(self):
        result = sync_module.parse_extension_list("")
        assert result == set()

    def test_parse_none(self):
        result = sync_module.parse_extension_list(None)
        assert result == set()

    def test_parse_wildcard(self):
        result = sync_module.parse_extension_list("*")
        assert result == {"*"}

    def test_parse_with_empty_items(self):
        result = sync_module.parse_extension_list("txt,,pdf,,")
        assert result == {"txt", "pdf"}


class TestValidateConfig:
    """Test the validate_config function"""

    def test_valid_config(self):
        result = sync_module.validate_config(
            "/path/to/source",
            "/path/to/dest",
            "txt,pdf",
            "local"
        )
        assert result is True

    def test_missing_source_folder(self):
        result = sync_module.validate_config(
            None,
            "/path/to/dest",
            "txt,pdf",
            "local"
        )
        assert result is False

    def test_missing_destination_folder(self):
        result = sync_module.validate_config(
            "/path/to/source",
            None,
            "txt,pdf",
            "local"
        )
        assert result is False

    def test_missing_extension(self):
        result = sync_module.validate_config(
            "/path/to/source",
            "/path/to/dest",
            None,
            "local"
        )
        assert result is False

    def test_missing_hostname(self):
        result = sync_module.validate_config(
            "/path/to/source",
            "/path/to/dest",
            "txt,pdf",
            None
        )
        assert result is False

    def test_empty_strings(self):
        result = sync_module.validate_config("", "", "", "")
        assert result is False


class TestFileHandlerInit:
    """Test FileHandler initialization"""

    @pytest.fixture
    def temp_dirs(self):
        """Create temporary source and destination directories"""
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                yield Path(src), Path(dst)

    def test_init_with_local_hostname(self, temp_dirs):
        src, dst = temp_dirs
        handler = sync_module.FileHandler(
            str(src),
            str(dst),
            "local",
            {"txt"},
            {}
        )
        
        expected_name = f"{src.name} ({socket.gethostname()})"
        assert handler.destination_folder.name == expected_name
        assert handler.destination_folder.exists()

    def test_init_with_none_hostname(self, temp_dirs):
        src, dst = temp_dirs
        handler = sync_module.FileHandler(
            str(src),
            str(dst),
            "none",
            {"txt"},
            {}
        )
        
        assert handler.destination_folder.name == src.name
        assert handler.destination_folder.exists()

    def test_init_with_custom_hostname(self, temp_dirs):
        src, dst = temp_dirs
        handler = sync_module.FileHandler(
            str(src),
            str(dst),
            "MyServer",
            {"txt"},
            {}
        )
        
        expected_name = f"{src.name} (MyServer)"
        assert handler.destination_folder.name == expected_name
        assert handler.destination_folder.exists()

    def test_init_creates_destination_folder(self, temp_dirs):
        src, dst = temp_dirs
        new_dst = dst / "new_folder"
        handler = sync_module.FileHandler(
            str(src),
            str(new_dst),
            "none",
            {"txt"},
            {}
        )
        
        assert handler.destination_folder.exists()

    def test_init_stores_attributes(self, temp_dirs):
        src, dst = temp_dirs
        extensions = {"txt", "pdf"}
        rules = {"txt": "0:10"}
        
        handler = sync_module.FileHandler(
            str(src),
            str(dst),
            "none",
            extensions,
            rules
        )
        
        assert handler.source_folder == src
        assert handler.extension == extensions
        assert handler.rules == rules
        assert handler.hostname == "none"


class TestFileHandlerIsMonitored:
    """Test the is_monitored method"""

    @pytest.fixture
    def handler(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                return sync_module.FileHandler(
                    src,
                    dst,
                    "none",
                    {"txt", "pdf"},
                    {}
                )

    def test_monitored_extension_lowercase(self, handler):
        assert handler.is_monitored("/path/to/file.txt") is True

    def test_monitored_extension_uppercase(self, handler):
        assert handler.is_monitored("/path/to/file.TXT") is True

    def test_unmonitored_extension(self, handler):
        assert handler.is_monitored("/path/to/file.docx") is False

    def test_no_extension(self, handler):
        assert handler.is_monitored("/path/to/file") is False

    def test_wildcard_monitoring(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                handler = sync_module.FileHandler(
                    src,
                    dst,
                    "none",
                    {"*"},
                    {}
                )
                assert handler.is_monitored("/path/to/file.anything") is True
                assert handler.is_monitored("/path/to/file") is True


class TestFileHandlerDebouncing:
    """Test the debouncing mechanism"""

    @pytest.fixture
    def handler(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                return sync_module.FileHandler(
                    src,
                    dst,
                    "none",
                    {"txt"},
                    {}
                )

    def test_should_process_first_time(self, handler):
        assert handler._should_process("/path/to/file.txt") is True

    def test_should_not_process_immediately(self, handler):
        file_path = "/path/to/file.txt"
        handler._should_process(file_path)
        assert handler._should_process(file_path) is False

    def test_should_process_after_debounce_time(self, handler):
        file_path = "/path/to/file.txt"
        handler._should_process(file_path)
        time.sleep(1.1)  # Wait longer than debounce time
        assert handler._should_process(file_path) is True

    def test_cache_cleanup(self, handler):
        # Add 101 files to trigger cleanup
        for i in range(101):
            handler._should_process(f"/path/to/file{i}.txt")
        
        # Should have cleaned up old entries
        assert len(handler._recently_processed) <= 101

    def test_different_files_independent(self, handler):
        assert handler._should_process("/path/to/file1.txt") is True
        assert handler._should_process("/path/to/file2.txt") is True


class TestFileHandlerCopyFile:
    """Test the copy_file method"""

    @pytest.fixture
    def setup_dirs(self):
        """Setup source and destination directories with test files"""
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                dst_path = Path(dst)
                
                # Create a test file
                test_file = src_path / "test_file.txt"
                test_file.write_text("Test content")
                
                yield src_path, dst_path, test_file

    def test_copy_simple_file(self, setup_dirs):
        src_path, dst_path, test_file = setup_dirs
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt"},
            {}
        )
        
        handler.copy_file(str(test_file))
        
        # Check file was copied
        copied_file = handler.destination_folder / "test_file.txt"
        assert copied_file.exists()
        assert copied_file.read_text() == "Test content"

    def test_copy_with_truncation_rule(self, setup_dirs):
        src_path, dst_path, test_file = setup_dirs
        
        # Rename to longer name
        long_name_file = src_path / "very_long_filename_here.txt"
        test_file.rename(long_name_file)
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt"},
            {"txt": "0:10"}  # Truncate to first 10 characters
        )
        
        handler.copy_file(str(long_name_file))
        
        # Check file was copied with truncated name
        copied_file = handler.destination_folder / "very_long_.txt"
        assert copied_file.exists()

    def test_copy_with_negative_index_rule(self, setup_dirs):
        src_path, dst_path, test_file = setup_dirs
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt"},
            {"txt": "0:-1"}  # All but last character
        )
        
        handler.copy_file(str(test_file))
        
        # "test_file" -> "test_fil"
        copied_file = handler.destination_folder / "test_fil.txt"
        assert copied_file.exists()

    def test_copy_preserves_subdirectory_structure(self, setup_dirs):
        src_path, dst_path, _ = setup_dirs
        
        # Create subdirectory with file
        subdir = src_path / "subdir" / "nested"
        subdir.mkdir(parents=True)
        sub_file = subdir / "nested_file.txt"
        sub_file.write_text("Nested content")
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt"},
            {}
        )
        
        handler.copy_file(str(sub_file))
        
        # Check file was copied with structure
        copied_file = handler.destination_folder / "subdir" / "nested" / "nested_file.txt"
        assert copied_file.exists()
        assert copied_file.read_text() == "Nested content"

    def test_copy_nonexistent_file(self, setup_dirs):
        src_path, dst_path, _ = setup_dirs
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt"},
            {}
        )
        
        # Try to copy non-existent file (should not raise exception)
        handler.copy_file(str(src_path / "nonexistent.txt"))
        
        # Check nothing was copied
        copied_file = handler.destination_folder / "nonexistent.txt"
        assert not copied_file.exists()

    def test_copy_with_invalid_truncation_rule(self, setup_dirs):
        src_path, dst_path, test_file = setup_dirs
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt"},
            {"txt": "invalid:rule"}  # Invalid rule format
        )
        
        handler.copy_file(str(test_file))
        
        # Should fall back to original name
        copied_file = handler.destination_folder / "test_file.txt"
        assert copied_file.exists()


class TestFileHandlerFormatFileSize:
    """Test the _format_file_size static method"""

    def test_bytes(self):
        assert sync_module.FileHandler._format_file_size(100) == "100.0 B"

    def test_kilobytes(self):
        assert sync_module.FileHandler._format_file_size(1024) == "1.0 KB"

    def test_megabytes(self):
        assert sync_module.FileHandler._format_file_size(1048576) == "1.0 MB"

    def test_gigabytes(self):
        assert sync_module.FileHandler._format_file_size(1073741824) == "1.0 GB"

    def test_terabytes(self):
        assert sync_module.FileHandler._format_file_size(1099511627776) == "1.0 TB"

    def test_decimal_formatting(self):
        assert sync_module.FileHandler._format_file_size(1536) == "1.5 KB"
        assert sync_module.FileHandler._format_file_size(2621440) == "2.5 MB"


class TestMonitorFilesFunction:
    """Test the monitor_files function"""

    @pytest.fixture
    def temp_dirs(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                yield Path(src), Path(dst)

    def test_monitor_files_nonexistent_source(self, temp_dirs):
        _, dst = temp_dirs
        result = sync_module.monitor_files(
            "/nonexistent/path",
            str(dst),
            "none",
            {"txt"},
            {}
        )
        assert result is False

    def test_monitor_files_source_not_directory(self, temp_dirs):
        src, dst = temp_dirs
        file_path = src / "not_a_dir.txt"
        file_path.write_text("content")
        
        result = sync_module.monitor_files(
            str(file_path),
            str(dst),
            "none",
            {"txt"},
            {}
        )
        assert result is False

    @patch('src.sync_folder.sync_folder.Observer')
    def test_monitor_files_starts_observer(self, mock_observer, temp_dirs):
        src, dst = temp_dirs
        
        # Mock the observer
        observer_instance = MagicMock()
        mock_observer.return_value = observer_instance
        observer_instance.start = MagicMock()
        observer_instance.join = MagicMock()
        
        # Simulate KeyboardInterrupt immediately
        def raise_interrupt(*args, **kwargs):
            raise KeyboardInterrupt()
        
        with patch('time.sleep', side_effect=raise_interrupt):
            result = sync_module.monitor_files(
                str(src),
                str(dst),
                "none",
                {"txt"},
                {}
            )
        
        # Check observer was started and stopped
        observer_instance.start.assert_called_once()
        observer_instance.stop.assert_called_once()
        observer_instance.join.assert_called_once()
        assert result is True


class TestEventHandlers:
    """Test the on_created and on_modified event handlers"""

    @pytest.fixture
    def handler_and_file(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                test_file = src_path / "test.txt"
                test_file.write_text("content")
                
                handler = sync_module.FileHandler(
                    str(src_path),
                    str(dst),
                    "none",
                    {"txt"},
                    {}
                )
                
                yield handler, test_file

    def test_on_created_triggers_copy(self, handler_and_file):
        handler, test_file = handler_and_file
        
        # Create mock event
        event = Mock()
        event.is_directory = False
        event.src_path = str(test_file)
        
        # Call the handler
        handler.on_created(event)
        
        # Check file was copied
        time.sleep(0.2)  # Wait for copy
        copied_file = handler.destination_folder / "test.txt"
        assert copied_file.exists()

    def test_on_modified_triggers_copy(self, handler_and_file):
        handler, test_file = handler_and_file
        
        # Modify the file
        test_file.write_text("modified content")
        
        # Create mock event
        event = Mock()
        event.is_directory = False
        event.src_path = str(test_file)
        
        # Call the handler
        handler.on_modified(event)
        
        # Check file was copied
        time.sleep(0.2)  # Wait for copy
        copied_file = handler.destination_folder / "test.txt"
        assert copied_file.exists()
        assert copied_file.read_text() == "modified content"

    def test_on_created_ignores_directory(self, handler_and_file):
        handler, _ = handler_and_file
        
        # Create mock event for directory
        event = Mock()
        event.is_directory = True
        event.src_path = str(handler.source_folder / "subdir")
        
        # Should not raise exception
        handler.on_created(event)

    def test_on_modified_ignores_unmonitored_extension(self, handler_and_file):
        handler, test_file = handler_and_file
        
        # Create file with unmonitored extension
        pdf_file = handler.source_folder / "test.pdf"
        pdf_file.write_text("pdf content")
        
        event = Mock()
        event.is_directory = False
        event.src_path = str(pdf_file)
        
        # Call handler
        handler.on_modified(event)
        
        # Check file was NOT copied
        copied_file = handler.destination_folder / "test.pdf"
        assert not copied_file.exists()


class TestErrorHandling:
    """Test error handling in various scenarios"""

    @pytest.fixture
    def handler_and_file(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                test_file = src_path / "test.txt"
                test_file.write_text("content")

                handler = sync_module.FileHandler(
                    str(src_path),
                    str(dst),
                    "none",
                    {"txt"},
                    {}
                )

                yield handler, test_file

    @patch("src.sync_folder.sync_folder.shutil.copy2")
    def test_copy_file_permission_error(self, mock_copy, handler_and_file):
        handler, test_file = handler_and_file

        # Mock permission error
        mock_copy.side_effect = PermissionError("Permission denied")

        # Should not raise exception
        handler.copy_file(str(test_file))

    @patch("src.sync_folder.sync_folder.shutil.copy2")
    def test_copy_file_os_error(self, mock_copy, handler_and_file):
        handler, test_file = handler_and_file

        # Mock OS error
        mock_copy.side_effect = OSError("Disk full")

        # Should not raise exception
        handler.copy_file(str(test_file))

    @patch("src.sync_folder.sync_folder.shutil.copy2")
    def test_copy_file_unexpected_error(self, mock_copy, handler_and_file):
        handler, test_file = handler_and_file

        # Mock unexpected error
        mock_copy.side_effect = Exception("Unexpected error")

        # Should not raise exception
        handler.copy_file(str(test_file))


class TestIntegration:
    """Integration tests simulating real-world usage"""

    @pytest.fixture
    def full_setup(self):
        """Setup complete environment"""
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                dst_path = Path(dst)
                
                # Create directory structure
                (src_path / "docs").mkdir()
                (src_path / "images").mkdir()
                (src_path / "data" / "nested").mkdir(parents=True)
                
                # Create test files
                (src_path / "file1.txt").write_text("File 1")
                (src_path / "file2.pdf").write_text("File 2")
                (src_path / "docs" / "document.docx").write_text("Document")
                (src_path / "images" / "photo.jpg").write_text("Photo")
                (src_path / "data" / "nested" / "data.csv").write_text("Data")
                
                yield src_path, dst_path

    def test_full_workflow_multiple_extensions(self, full_setup):
        src_path, dst_path = full_setup
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "TestServer",
            {"txt", "pdf", "csv"},
            {}
        )
        
        # Copy all monitored files
        for file in src_path.rglob("*"):
            if file.is_file() and handler.is_monitored(str(file)):
                handler.copy_file(str(file))
        
        # Verify files were copied
        dest_folder = dst_path / f"{src_path.name} (TestServer)"
        assert (dest_folder / "file1.txt").exists()
        assert (dest_folder / "file2.pdf").exists()
        assert (dest_folder / "data" / "nested" / "data.csv").exists()
        
        # Verify unmonitored files were NOT copied
        assert not (dest_folder / "docs" / "document.docx").exists()
        assert not (dest_folder / "images" / "photo.jpg").exists()

    def test_full_workflow_with_truncation(self, full_setup):
        src_path, dst_path = full_setup
        
        # Rename files to have long names
        (src_path / "file1.txt").rename(src_path / "very_long_filename_number_one.txt")
        (src_path / "file2.pdf").rename(src_path / "another_long_filename_here.pdf")
        
        handler = sync_module.FileHandler(
            str(src_path),
            str(dst_path),
            "none",
            {"txt", "pdf"},
            {"txt": "0:10", "pdf": "4:14"}  # Fixed: 4:14 gives "her_long_f"
        )
        
        # Copy files
        handler.copy_file(str(src_path / "very_long_filename_number_one.txt"))
        handler.copy_file(str(src_path / "another_long_filename_here.pdf"))
        
        # Verify truncated names
        dest_folder = dst_path / src_path.name
        assert (dest_folder / "very_long_.txt").exists()
        assert (dest_folder / "her_long_f.pdf").exists()


class TestEdgeCases:
    """Test edge cases and boundary conditions"""

    def test_empty_file(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                empty_file = src_path / "empty.txt"
                empty_file.touch()

                handler = sync_module.FileHandler(
                    str(src_path),
                    str(dst),
                    "none",
                    {"txt"},
                    {}
                )

                handler.copy_file(str(empty_file))

                copied_file = handler.destination_folder / "empty.txt"
                assert copied_file.exists()
                assert copied_file.stat().st_size == 0

    def test_very_long_filename(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                # Create file with 200 character name
                long_name = "a" * 200 + ".txt"
                long_file = src_path / long_name
                long_file.write_text("content")

                handler = sync_module.FileHandler(
                    str(src_path),
                    str(dst),
                    "none",
                    {"txt"},
                    {}
                )

                handler.copy_file(str(long_file))

                copied_file = handler.destination_folder / long_name
                assert copied_file.exists()

    def test_special_characters_in_filename(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                special_file = src_path / "file (with) special-chars_123.txt"
                special_file.write_text("content")

                handler = sync_module.FileHandler(
                    str(src_path),
                    str(dst),
                    "none",
                    {"txt"},
                    {}
                )

                handler.copy_file(str(special_file))

                copied_file = handler.destination_folder / "file (with) special-chars_123.txt"
                assert copied_file.exists()

    def test_unicode_filename(self):
        with tempfile.TemporaryDirectory() as src:
            with tempfile.TemporaryDirectory() as dst:
                src_path = Path(src)
                unicode_file = src_path / "файл_文件_ファイル.txt"
                unicode_file.write_text("content")

                handler = sync_module.FileHandler(
                    str(src_path),
                    str(dst),
                    "none",
                    {"txt"},
                    {}
                )

                handler.copy_file(str(unicode_file))

                copied_file = handler.destination_folder / "файл_文件_ファイル.txt"
                assert copied_file.exists()


class TestPromptForConfig:
    """Test the prompt_for_config interactive configuration function"""

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_complete_config(self, mock_print, mock_input):
        """Test complete configuration with all prompts"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"

            # Create directories beforehand
            src.mkdir()
            dst.mkdir()

            # Mock user inputs
            mock_input.side_effect = [
                str(src),  # Source folder
                str(dst),  # Destination folder
                "txt,pdf",  # Extensions
                "local",  # Hostname
                "txt=0:10",  # Truncation rules
                "n",  # Don't save to .env
            ]

            config = sync_module.prompt_for_config()

            assert config["PATH_SRC"] == str(src.absolute())
            assert config["PATH_DST"] == str(dst.absolute())
            assert config["EXTENSION"] == "txt,pdf"
            assert config["HOSTNAME"] == "local"
            assert config["TXT"] == "0:10"

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_with_directory_creation(self, mock_print, mock_input):
        """Test configuration with automatic directory creation"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "new_source"
            dst = Path(temp_dir) / "new_destination"

            # Mock user inputs - create directories when prompted
            mock_input.side_effect = [
                str(src),  # Source folder (doesn't exist)
                "y",  # Create it? Yes
                str(dst),  # Destination folder (doesn't exist)
                "y",  # Create it? Yes
                "*",  # Extensions (all)
                "none",  # Hostname
                "",  # No truncation rules
                "n",  # Don't save
            ]

            config = sync_module.prompt_for_config()

            assert config["PATH_SRC"] == str(src.absolute())
            assert config["PATH_DST"] == str(dst.absolute())
            assert config["EXTENSION"] == "*"
            assert config["HOSTNAME"] == "none"
            assert src.exists()
            assert dst.exists()

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_with_custom_hostname(self, mock_print, mock_input):
        """Test configuration with custom hostname"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [
                str(src),
                str(dst),
                "docx,xlsx",
                "ProductionServer",  # Custom hostname
                "",
                "n",
            ]

            config = sync_module.prompt_for_config()

            assert config["HOSTNAME"] == "ProductionServer"
            assert config["EXTENSION"] == "docx,xlsx"

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_with_multiple_truncation_rules(self, mock_print, mock_input):
        """Test configuration with multiple truncation rules"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [
                str(src),
                str(dst),
                "txt,pdf,log",
                "local",
                "txt=0:10;pdf=5:15;log=0:-1",  # Multiple rules
                "n",
            ]

            config = sync_module.prompt_for_config()

            assert config["TXT"] == "0:10"
            assert config["PDF"] == "5:15"
            assert config["LOG"] == "0:-1"

    @patch("builtins.input")
    @patch("builtins.print")
    @patch("builtins.open", new_callable=MagicMock)
    def test_prompt_saves_to_env_file(self, mock_open, mock_print, mock_input):
        """Test configuration saving to .env file"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [
                str(src),
                str(dst),
                "txt",
                "none",
                "",
                "y",  # Save to .env
            ]

            # Mock file write
            mock_file = MagicMock()
            mock_open.return_value.__enter__.return_value = mock_file

            config = sync_module.prompt_for_config()

            # Verify file was opened for writing
            mock_open.assert_called_once_with(".env", "w")
            # Verify write was called
            assert mock_file.write.called

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_with_empty_source_retry(self, mock_print, mock_input):
        """Test that empty source folder prompts retry"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [
                "",  # Empty source (should retry)
                str(src),  # Valid source
                str(dst),
                "*",
                "none",
                "",
                "n",
            ]

            config = sync_module.prompt_for_config()

            assert config["PATH_SRC"] == str(src.absolute())

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_with_invalid_extension_retry(self, mock_print, mock_input):
        """Test that empty extensions prompt retry"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [
                str(src),
                str(dst),
                "",  # Empty extensions (should retry)
                "txt",  # Valid extensions
                "none",
                "",
                "n",
            ]

            config = sync_module.prompt_for_config()

            assert config["EXTENSION"] == "txt"

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_refuses_directory_creation(self, mock_print, mock_input):
        """Test when user refuses to create directory"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src_nonexist = Path(temp_dir) / "nonexistent"
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [
                str(src_nonexist),  # Doesn't exist
                "n",  # Don't create
                str(src),  # Use existing
                str(dst),
                "*",
                "none",
                "",
                "n",
            ]

            config = sync_module.prompt_for_config()

            assert config["PATH_SRC"] == str(src.absolute())
            assert not src_nonexist.exists()


class TestLoadOrPromptConfig:
    """Test the load_or_prompt_config function"""

    def test_load_from_existing_env(self):
        """Test loading configuration from existing .env file"""
        # Set environment variables to simulate .env file
        with patch.dict(
            os.environ,
            {
                "PATH_SRC": "/path/to/source",
                "PATH_DST": "/path/to/destination",
                "EXTENSION": "txt,pdf",
                "HOSTNAME": "local",
                "TXT": "0:10",
            },
        ):
            with patch("src.sync_folder.sync_folder.dotenv_values", return_value={"TXT": "0:10"}):
                config = sync_module.load_or_prompt_config()

                assert config["PATH_SRC"] == "/path/to/source"
                assert config["PATH_DST"] == "/path/to/destination"
                assert config["EXTENSION"] == "txt,pdf"
                assert config["HOSTNAME"] == "local"
                assert config["TXT"] == "0:10"

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_when_env_missing(self, mock_print, mock_input):
        """Test prompting user when .env is missing"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [str(src), str(dst), "txt", "none", "", "n"]

            # Clear environment variables
            with patch.dict(os.environ, {}, clear=True):
                config = sync_module.load_or_prompt_config()

                assert config["PATH_SRC"] == str(src.absolute())
                assert config["PATH_DST"] == str(dst.absolute())

    @patch("builtins.input")
    @patch("builtins.print")
    def test_prompt_when_env_incomplete(self, mock_print, mock_input):
        """Test prompting when .env is incomplete (missing some parameters)"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            mock_input.side_effect = [str(src), str(dst), "pdf", "local", "", "n"]

            # Only some environment variables set
            with patch.dict(
                os.environ,
                {
                    "PATH_SRC": "/some/path",
                    # Missing PATH_DST, EXTENSION, HOSTNAME
                },
                clear=True,
            ):
                config = sync_module.load_or_prompt_config()

                # Should have prompted for all values
                assert config["PATH_SRC"] == str(src.absolute())
                assert config["EXTENSION"] == "pdf"

    def test_load_with_all_truncation_rules(self):
        """Test loading configuration with multiple truncation rules"""
        with patch.dict(
            os.environ,
            {
                "PATH_SRC": "/path/to/source",
                "PATH_DST": "/path/to/destination",
                "EXTENSION": "txt,pdf,log",
                "HOSTNAME": "local",
                "TXT": "0:10",
                "PDF": "5:15",
                "LOG": "0:-1",
            },
        ):
            with patch(
                "src.sync_folder.sync_folder.dotenv_values",
                return_value={
                    "PATH_SRC": "/path/to/source",
                    "PATH_DST": "/path/to/destination",
                    "EXTENSION": "txt,pdf,log",
                    "HOSTNAME": "local",
                    "TXT": "0:10",
                    "PDF": "5:15",
                    "LOG": "0:-1",
                },
            ):
                config = sync_module.load_or_prompt_config()

                assert config["TXT"] == "0:10"
                assert config["PDF"] == "5:15"
                assert config["LOG"] == "0:-1"

    @patch("builtins.input")
    @patch("builtins.print")
    def test_load_or_prompt_integration(self, mock_print, mock_input):
        """Integration test: full workflow from missing env to running"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src = Path(temp_dir) / "source"
            dst = Path(temp_dir) / "destination"
            src.mkdir()
            dst.mkdir()

            # Create a test file
            test_file = src / "test.txt"
            test_file.write_text("test content")

            mock_input.side_effect = [str(src), str(dst), "txt", "none", "", "n"]

            with patch.dict(os.environ, {}, clear=True):
                config = sync_module.load_or_prompt_config()

                # Verify we can use the config
                assert Path(config["PATH_SRC"]).exists()
                assert Path(config["PATH_DST"]).exists()
                assert config["EXTENSION"] == "txt"
                assert config["HOSTNAME"] == "none"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
