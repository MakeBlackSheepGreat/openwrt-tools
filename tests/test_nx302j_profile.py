"""NX302J package identity, install preflight, and backup registration."""
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.adapter import Adapter, backup_cohort
from backend.model_compat import BOARDS, android_warning
from backend.package import hotspot_name
from backend.transport import Adb


class Transport:
    exe = 'fixture-adb'
    su = 'su'

    def __init__(self):
        self.commands = []

    def devices(self):
        return [{'serial': 'fixture-nx302j', 'state': 'device'}]

    def properties(self):
        return {
            'ro.product.model': 'NX302J', 'ro.product.device': 'NX302J',
            'ro.product.board': 'ums9620_2h10', 'ro.board.platform': 'ums9620',
            'ro.boot.slot_suffix': '_b', 'ro.boot.verifiedbootstate': 'orange',
            'ro.crypto.state': 'unencrypted', 'ro.crypto.type': '',
            'sys.boot_completed': '1',
        }

    def root_status(self):
        return 'ready'

    def shell(self, script, root=False):
        self.commands.append(script)
        if script == 'cat /proc/sys/kernel/random/boot_id':
            return 'fixture-boot'
        if script == 'settings get secure user_setup_complete':
            return '1'
        if 'echo NODE=$n' in script:
            return ('NODE=sda77\nDISK=sda\nSTORAGE_KIND=ufs\n'
                    'IDENTITY_KIND=ufs-descriptor-v1\nCID=' + 'a' * 32 +
                    '\nSECTOR_SIZE=4096\nSTART=4096\nSIZE=33550336\n'
                    'DISK_SIZE=33554432\nFREE=2097152\nSOURCE=/dev/block/dm-7\n')
        raise AssertionError(script)


class NX302JProfile(unittest.TestCase):
    def test_hotspot_and_board_mapping(self):
        profile = {'profile': 'nx302j', 'android_models': ['NX302J']}
        self.assertEqual(hotspot_name('nx302j'), 'Xiaoniu-OpenWrt')
        self.assertEqual(BOARDS['nx302j'], 'ums9620_2h10')
        self.assertIsNone(android_warning(profile, 'NX302J', 'ums9620_2h10'))
        self.assertIsNotNone(android_warning(profile, 'NX302J', 'wrong-board'))

    def test_probe_separates_device_and_board_and_uploads_ufs_helper(self):
        transport = Transport()
        helper = Mock(return_value='export E5_UFS_ID_HELPER=/tmp/e5-ufs-id\n')
        adapter = Adapter.__new__(Adapter)
        adapter.package = {'adapter': 'e5', 'profile': 'nx302j'}
        adapter.kind = 'e5'
        adapter.ctx = None
        adapter.root = Path(__file__).resolve().parents[1]
        adapter.adb = transport
        adapter.bind = Mock()
        adapter.legacy = SimpleNamespace(
            package_profile=lambda: {'profile': 'nx302j', 'android_models': ['NX302J']},
            storage_script=helper,
        )
        device = adapter.probe('fixture-nx302j', 'part', gpt_scan=False)
        self.assertEqual(device['android_device'], 'NX302J')
        self.assertEqual(device['android_board'], 'ums9620_2h10')
        self.assertEqual(device['board'], 'ums9620_2h10')
        self.assertNotIn('model_mismatch', device)
        self.assertEqual(adapter.legacy.ANDROID_SLOT, 'b')
        self.assertEqual(adapter.legacy.LINUX_SLOT, 'a')
        helper.assert_called_once_with()
        self.assertTrue(any('E5_UFS_ID_HELPER' in command for command in transport.commands))

    def test_backup_cohort_preserves_nx302j_boot_chain_containers(self):
        cohort = backup_cohort('nx302j')
        self.assertIn('dtbo', cohort)
        self.assertIn('vendor_boot', cohort)
        self.assertNotIn('dtbo', backup_cohort('m8'))

    def test_transport_reads_hardware_board_property(self):
        adb = Adb.__new__(Adb)
        commands = []
        adb.shell = lambda command: commands.append(command) or 'fixture'
        properties = adb.properties()
        self.assertIn('getprop ro.product.board', commands)
        self.assertEqual(properties['ro.product.board'], 'fixture')


if __name__ == '__main__':
    unittest.main()
