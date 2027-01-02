"""The commands the SKILL.md files document start from a plugin folder whose path has a space and a '$' in it.

Claude Code replaces ${CLAUDE_PLUGIN_ROOT} and ${CLAUDE_PLUGIN_DATA} in the text of a skill before Claude reads it, so
the test replaces them in the text too, instead of setting them in the environment. Each command is then run up to its
script, without the arguments that stand for files: the script answers with its usage, or the shell or the interpreter
says that it found no such file.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills")
COMMAND = re.compile(r"^.*?/scripts/[\w.-]+['\"]?")


def documented(skill):
    with open(os.path.join(SKILLS, skill, "SKILL.md"), encoding="utf-8") as f:
        blocks = re.findall(r"^[ ]*```bash\n(.*?)^[ ]*```", f.read(), re.M | re.S)
    return [line.strip() for block in blocks for line in block.splitlines() if "${CLAUDE_PLUGIN_ROOT}" in line]


class Commands(unittest.TestCase):
    def test_documented_commands_start_from_a_path_with_a_space(self):
        with tempfile.TemporaryDirectory() as d:
            root, data = os.path.join(d, "my $HOME plugins", "writing"), os.path.join(d, "my $HOME data", "writing-inline")
            shutil.copytree(SKILLS, os.path.join(root, "skills"))
            for skill, count in (("doc-flow", 4), ("doc-review", 5), ("social-post", 1)):
                commands = documented(skill)
                self.assertEqual(len(commands), count)
                for line in commands:
                    with self.subTest(line):
                        command = COMMAND.match(line).group(0)
                        command = command.replace("${CLAUDE_PLUGIN_ROOT}", root).replace("${CLAUDE_PLUGIN_DATA}", data)
                        p = subprocess.run(["bash", "-c", command], capture_output=True, text=True)
                        self.assertIn("usage:", p.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
