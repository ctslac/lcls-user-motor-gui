from unittest.mock import MagicMock

from lcls_user_motor_gui.save_and_restore import PVConfig, ValueConfig
from lcls_user_motor_gui.widgets.stage_settings import StageSettings


class FakeComboBox:
    def __init__(self, index, text):
        self.index = index
        self.text = text

    def currentIndex(self):
        return self.index

    def currentText(self):
        return self.text


class FakeLineEdit:
    def __init__(self):
        self.value = ""

    def setText(self, value):
        self.value = value

    def text(self):
        return self.value


class FakeDialog:
    Accepted = 1

    def __init__(self, parent=None):
        self.parent = parent

    def exec_(self):
        self.lineEdit_template_name.setText("My Template")
        self.lineEdit_template_desc.setText("Template description")
        self.lineEdit_template_file.setText("/tmp/my_template.toml")
        return self.Accepted


def fake_load_ui(filename, dialog):
    dialog.label_axis_value = FakeLineEdit()
    dialog.lineEdit_template_name = FakeLineEdit()
    dialog.lineEdit_template_desc = FakeLineEdit()
    dialog.lineEdit_template_file = FakeLineEdit()
    dialog.pushButton_browse_template_file = MagicMock()


def test_convert_axis_to_template(monkeypatch):
    pv_config = PVConfig(
        name="Axis 1",
        desc="Writable NC parameters for Axis 1",
        schema_ver=0,
        metadata={"axis": "Axis 1", "axis_index": 1},
        data=[("${axis_prefix}:Param:Goal", "${axis_prefix}:Param:Val_RBV")],
    )
    template_config = ValueConfig(
        name="Axis 1",
        desc="Writable NC parameters for Axis 1",
        schema_ver=0,
        metadata={"existing": "metadata"},
        data=[("${axis_prefix}:Param:Goal", "${axis_prefix}:Param:Val_RBV", 5)],
    )

    mock_get_live_config = MagicMock(return_value=template_config)
    mock_config_to_file = MagicMock()
    monkeypatch.setattr(
        "lcls_user_motor_gui.widgets.stage_settings.QDialog", FakeDialog
    )
    monkeypatch.setattr(
        "lcls_user_motor_gui.widgets.stage_settings.loadUi", fake_load_ui
    )
    monkeypatch.setattr(
        "lcls_user_motor_gui.widgets.stage_settings.get_live_config",
        mock_get_live_config,
    )
    monkeypatch.setattr(
        "lcls_user_motor_gui.widgets.stage_settings.config_to_file",
        mock_config_to_file,
    )

    user_input_widget = MagicMock()
    user_input_widget.prefixName = "TST:UM"
    user_input_widget.loaded_config_path = "/tmp"

    stage_settings = StageSettings.__new__(StageSettings)
    stage_settings.logger = MagicMock()
    stage_settings.user_input_widget = user_input_widget
    stage_settings.comboBox_convert_to_template = FakeComboBox(0, "Axis 1")
    stage_settings.checkBox_use_existing_config = MagicMock()
    stage_settings.checkBox_use_existing_config.isChecked.return_value = False
    stage_settings.get_axis_pv_config = MagicMock(return_value=pv_config)
    stage_settings.load_configs_from_user_input = MagicMock()

    stage_settings.convert_axis_to_template()

    stage_settings.get_axis_pv_config.assert_called_once_with(
        0, "Axis 1", "TST:UM:MMS:01:NC:"
    )
    mock_get_live_config.assert_called_once_with(
        pv_config,
        macros={"axis_prefix": "TST:UM:MMS:01:NC:"},
        as_template=True,
    )
    mock_config_to_file.assert_called_once_with(
        "/tmp/my_template.toml", template_config
    )
    user_input_widget.load_configs.assert_called_once_with()
    stage_settings.load_configs_from_user_input.assert_called_once_with()

    assert template_config.name == "My Template"
    assert template_config.desc == "Template description"
    assert template_config.metadata == {
        "existing": "metadata",
        "axis": "Axis 1",
        "axis_index": 1,
    }


def test_axis_prefix_macro_round_trip():
    config = PVConfig(
        name="Axis 1",
        desc="Writable NC parameters for Axis 1",
        schema_ver=0,
        metadata={},
        data=[
            (
                "TST:UM:MMS:01:NC:Param:Goal",
                "TST:UM:MMS:01:NC:Param:Val_RBV",
            )
        ],
    )

    template = config.configure_macros({"axis_prefix": "TST:UM:MMS:01:NC:"})
    assert template.data == [
        (
            "${axis_prefix}:Param:Goal",
            "${axis_prefix}:Param:Val_RBV",
        )
    ]

    applied = template.apply_macros({"axis_prefix": "TST:UM:MMS:02:NC:"})
    assert applied.data == [
        (
            "TST:UM:MMS:02:NC:Param:Goal",
            "TST:UM:MMS:02:NC:Param:Val_RBV",
        )
    ]


# ============================================================================
# Hardware Compatibility Tests
# ============================================================================


class TestHardwareConfigCompatibility:
    """Test suite for hardware configuration compatibility checking."""

    def setup_method(self):
        """Set up common fixtures for hardware compatibility tests."""
        self.user_input_widget = MagicMock()
        self.user_input_widget.prefixName = "RIX:UM1"
        self.stage_settings = StageSettings.__new__(StageSettings)
        self.stage_settings.logger = MagicMock()
        self.stage_settings.user_input_widget = self.user_input_widget

    def test_compatible_separate_drive_encoder_same_types(self):
        """Test that configs with separate drive/encoder of same types are compatible."""
        # Both have separate drive (EL7062) + encoder (EL5042)
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7062_2",
            target_enc_id="EL5042_2",
        )
        assert compatible is True

    def test_compatible_same_drive_encoder(self):
        """Test that configs with same drive/encoder hardware are compatible."""
        # Both have same hardware (EL7062 for drive and encoder)
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL7062_1",
            target_drive_id="EL7062_3",
            target_enc_id="EL7062_3",
        )
        assert compatible is True

    def test_incompatible_separate_to_same(self):
        """Test that separate drive/encoder config cannot apply to same hardware axis."""
        # Source has separate (EL7062 + EL5042), target has same (EL7062 for both)
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7062_3",
            target_enc_id="EL7062_3",
        )
        assert compatible is False

    def test_incompatible_same_to_separate(self):
        """Test that same hardware config cannot apply to separate drive/encoder axis."""
        # Source has same (EL7062 for both), target has separate (EL7062 + EL5042)
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL7062_1",
            target_drive_id="EL7062_2",
            target_enc_id="EL5042_2",
        )
        assert compatible is False

    def test_incompatible_different_hardware_types(self):
        """Test that different hardware types are incompatible (both separate)."""
        # Both have separate hardware but different types
        # Source: EL7062 + EL5042, Target: EL7048 + EL5021
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7048_2",
            target_enc_id="EL5021_2",
        )
        assert compatible is False

    def test_incompatible_drive_type_mismatch(self):
        """Test that mismatched drive types are incompatible."""
        # Both have separate hardware but different drive types
        # Source: EL7062 + EL5042, Target: EL7048 + EL5042
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7048_2",
            target_enc_id="EL5042_2",
        )
        assert compatible is False

    def test_incompatible_encoder_type_mismatch(self):
        """Test that mismatched encoder types are incompatible."""
        # Both have separate hardware but different encoder types
        # Source: EL7062 + EL5042, Target: EL7062 + EL5021
        compatible = self.stage_settings._is_hardware_config_compatible(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7062_2",
            target_enc_id="EL5021_2",
        )
        assert compatible is False

    def test_message_separate_to_same(self):
        """Test error message for separate-to-same incompatibility."""
        message = self.stage_settings._get_incompatibility_message(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7062_3",
            target_enc_id="EL7062_3",
            target_axis_name="Axis_06",
        )
        assert "Axis_06" in message
        assert "EL7062" in message and "EL5042" in message
        assert "[same hardware]" in message
        assert "incompatible" in message.lower()

    def test_message_same_to_separate(self):
        """Test error message for same-to-separate incompatibility."""
        message = self.stage_settings._get_incompatibility_message(
            source_drive_id="EL7062_1",
            source_enc_id="EL7062_1",
            target_drive_id="EL7062_2",
            target_enc_id="EL5042_2",
            target_axis_name="Axis_01",
        )
        assert "Axis_01" in message
        assert "EL7062" in message and "EL5042" in message
        assert "[same hardware]" in message
        assert "incompatible" in message.lower()

    def test_message_type_mismatch(self):
        """Test error message for hardware type mismatch."""
        message = self.stage_settings._get_incompatibility_message(
            source_drive_id="EL7062_1",
            source_enc_id="EL5042_1",
            target_drive_id="EL7048_2",
            target_enc_id="EL5042_2",
            target_axis_name="Axis_02",
        )
        assert "Axis_02" in message
        assert "EL7062" in message
        assert "EL7048" in message
        assert "incompatible" in message.lower()

    def test_message_with_none_values(self):
        """Test error message generation when hardware IDs are None."""
        message = self.stage_settings._get_incompatibility_message(
            source_drive_id=None,
            source_enc_id="EL5042_1",
            target_drive_id="EL7062_2",
            target_enc_id="EL7062_2",
            target_axis_name="Axis_05",
        )
        assert "Axis_05" in message
        assert "Unknown" in message
        assert "incompatible" in message.lower()


class TestApplyConfigToAxisWithHardwareCheck:
    """Test apply_config_to_axis() with hardware compatibility validation."""

    def setup_method(self):
        """Set up common test fixtures."""
        self.user_input_widget = MagicMock()
        self.user_input_widget.prefixName = "RIX:UM1"
        self.stage_settings = StageSettings.__new__(StageSettings)
        self.stage_settings.logger = MagicMock()
        self.stage_settings.user_input_widget = self.user_input_widget
        self.stage_settings.stage_list_widget = MagicMock()
        self.stage_settings.comboBox_config_to_axis = FakeComboBox(0, "Axis_02")

    def test_apply_config_compatible_separate_hardware(self, monkeypatch):
        """Test applying config with separate hardware to compatible target."""
        # Config: EL7062 + EL5042, Target: EL7062 + EL5042 (compatible)
        config = ValueConfig(
            name="Axis_01_Config",
            desc="Test config",
            schema_ver=0,
            metadata={
                "axis": "Axis_01",
                "axis_index": 1,
                "drive_id": "EL7062_1",
                "encoder_id": "EL5042_1",
            },
            data=[
                ("${axis_prefix}:Param:Goal", "${axis_prefix}:Param:Val_RBV", 1),
                (
                    "${drive_coe_prefix}:AppDel:Goal",
                    "${drive_coe_prefix}:AppDel:Val_RBV",
                    0,
                ),
            ],
        )
        self.user_input_widget.loaded_configs = {"my_config": config}
        self.stage_settings.stage_list_widget.currentText.return_value = "my_config"

        # Target has same hardware configuration
        self.stage_settings.get_linked_drive_id = MagicMock(return_value="EL7062_2")
        self.stage_settings.get_linked_drive_channel = MagicMock(return_value="01")
        self.stage_settings.get_linked_encoder_id = MagicMock(return_value="EL5042_2")
        self.stage_settings.get_linked_encoder_channel = MagicMock(return_value="01")

        self.stage_settings.get_coe_pvs_for_hardware = MagicMock(
            side_effect=[
                ("RIX:UM1:EL7062:02:COE:01", []),
            ]
        )

        self.stage_settings.get_config_axis_prefix = MagicMock(
            return_value="RIX:UM1:MMS:01:NC:"
        )

        applied_config = MagicMock()
        config.apply_macros = MagicMock(return_value=applied_config)

        monkeypatch.setattr(
            "lcls_user_motor_gui.widgets.stage_settings.put_live_config",
            MagicMock(),
        )

        # Execute
        self.stage_settings.apply_config_to_axis()

        # Verify: should not log any warning about incompatibility
        assert not any(
            "incompatible" in str(call).lower()
            for call in self.stage_settings.logger.warning.call_args_list
        )

    def test_apply_config_incompatible_separate_to_same(self, monkeypatch):
        """Test that incompatible config (separate→same) raises warning and returns."""
        # Config: EL7062 + EL5042, Target: EL7062 + EL7062 (incompatible)
        config = ValueConfig(
            name="Axis_01_Config",
            desc="Test config",
            schema_ver=0,
            metadata={
                "axis": "Axis_01",
                "axis_index": 1,
                "drive_id": "EL7062_1",
                "encoder_id": "EL5042_1",
            },
            data=[("${axis_prefix}:Param:Goal", "${axis_prefix}:Param:Val_RBV", 1)],
        )
        self.user_input_widget.loaded_configs = {"my_config": config}
        self.stage_settings.stage_list_widget.currentText.return_value = "my_config"

        # Target has same hardware (incompatible)
        self.stage_settings.get_linked_drive_id = MagicMock(return_value="EL7062_3")
        self.stage_settings.get_linked_encoder_id = MagicMock(return_value="EL7062_3")

        mock_message_box = MagicMock()
        monkeypatch.setattr(
            "lcls_user_motor_gui.widgets.stage_settings.QMessageBox.warning",
            mock_message_box,
        )

        # Execute
        self.stage_settings.apply_config_to_axis()

        # Verify: warning dialog was shown
        assert mock_message_box.called
        call_args = mock_message_box.call_args
        assert "Incompatible Hardware Configuration" in call_args[0]

        # Verify: logger warning was called
        self.stage_settings.logger.warning.assert_called()

    def test_apply_config_incompatible_same_to_separate(self, monkeypatch):
        """Test that incompatible config (same→separate) raises warning and returns."""
        # Config: EL7062 + EL7062, Target: EL7062 + EL5042 (incompatible)
        config = ValueConfig(
            name="Axis_06_Config",
            desc="Test config",
            schema_ver=0,
            metadata={
                "axis": "Axis_06",
                "axis_index": 6,
                "drive_id": "EL7062_3",
                "encoder_id": "EL7062_3",
            },
            data=[("${axis_prefix}:Param:Goal", "${axis_prefix}:Param:Val_RBV", 1)],
        )
        self.user_input_widget.loaded_configs = {"my_config": config}
        self.stage_settings.stage_list_widget.currentText.return_value = "my_config"

        # Target has separate hardware (incompatible)
        self.stage_settings.get_linked_drive_id = MagicMock(return_value="EL7062_1")
        self.stage_settings.get_linked_encoder_id = MagicMock(return_value="EL5042_1")

        mock_message_box = MagicMock()
        monkeypatch.setattr(
            "lcls_user_motor_gui.widgets.stage_settings.QMessageBox.warning",
            mock_message_box,
        )

        # Execute
        self.stage_settings.apply_config_to_axis()

        # Verify: warning dialog was shown
        assert mock_message_box.called
        call_args = mock_message_box.call_args
        assert "Incompatible Hardware Configuration" in call_args[0]
