import os
import sys
import tempfile
from unittest import mock

from pysmt.cmd import install
from pysmt.cmd.installers import base
from pysmt.cmd.installers.base import SolverInstaller, pip_install_command
from pysmt.exceptions import PysmtException
from tests import TestCase, main, skipIfSolverNotAvailable


class TestInstallers(TestCase):
    def test_run_python_path_with_space(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "with space", "echo.py")
            os.makedirs(os.path.dirname(script))
            with open(script, "w") as f:
                f.write("import sys; print(sys.argv[1])")
            arg = os.path.join(tmp, "another dir")
            out = SolverInstaller.run_python([script, arg], get_output=True)
            self.assertEqual(out.strip(), arg)

    def pip_command(self, has_pip, uv_path, **kwargs):
        spec = object() if has_pip else None
        with (
            mock.patch.object(base.importlib.util, "find_spec", return_value=spec),
            mock.patch.object(base.shutil, "which", return_value=uv_path),
        ):
            return pip_install_command(["z3-solver==1.0"], **kwargs)

    def test_pip_install_command_uses_pip(self):
        cmd = self.pip_command(True, "/bin/uv")
        self.assertEqual(
            cmd, [sys.executable, "-m", "pip", "install", "z3-solver==1.0"]
        )
        cmd = self.pip_command(True, None, target="/tmp/t", force=True)
        self.assertEqual(
            cmd[4:],
            ["--target", "/tmp/t", "--upgrade", "--force-reinstall", "z3-solver==1.0"],
        )

    def test_pip_install_command_falls_back_to_uv(self):
        cmd = self.pip_command(False, "/bin/uv", target="/tmp/t", force=True)
        self.assertEqual(
            cmd,
            ["uv", "pip", "install", "--python", sys.executable]
            + ["--target", "/tmp/t", "--upgrade", "--reinstall", "z3-solver==1.0"],
        )

    def test_pip_install_command_without_pip_or_uv(self):
        with self.assertRaises(PysmtException):
            self.pip_command(False, None)

    def test_install_yices_from_wheels(self):
        with tempfile.TemporaryDirectory() as tmp:
            argv = ["pysmt-install", "--yices", "--confirm-agreement"]
            with (
                mock.patch.object(sys, "argv", argv + ["--install-path", tmp]),
                mock.patch.object(install, "pip_install") as pip_install,
            ):
                install.main()
        pip_install.assert_called_once()
        names = [r.split("==")[0] for r in pip_install.call_args.args[0]]
        self.assertEqual(names, ["yices", "yices-solver"])

    @skipIfSolverNotAvailable("yices")
    def test_yices_library_lookup(self):
        from pysmt.solvers import yices

        find = yices._find_library_or_bundled_yices
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "lib"))
            for name in ["libyices.a", "libyices.so.2.6.5"]:
                open(os.path.join(tmp, "lib", name), "w").close()
            spec = mock.Mock(submodule_search_locations=[tmp])
            with mock.patch.object(
                yices.importlib.util, "find_spec", return_value=spec
            ):
                with mock.patch.object(yices, "_find_library", return_value=None):
                    bundled = os.path.join(tmp, "lib", "libyices.so.2.6.5")
                    self.assertEqual(find("yices"), bundled)
                    self.assertIsNone(find("gmp"))
                # A system libyices takes precedence over the bundled one
                with mock.patch.object(yices, "_find_library", return_value="sys"):
                    self.assertEqual(find("yices"), "sys")


if __name__ == "__main__":
    main()
