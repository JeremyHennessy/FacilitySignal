from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from scripts.fiscal_verification_read import HOST, FILES, read_fiscal


@patch("scripts.fiscal_verification_read.sleep")
class TestFiscalVerificationRead(TestCase):
    def test_only_one_retry_with_identical_arguments(self, pause):
        for path in FILES:
            for result in (b"ok", HTTPError(HOST+path,503,"busy",{},None), ValueError("bytes")):
                with self.subTest(path=path, result=str(result)):
                    pause.reset_mock()
                    error = HTTPError(HOST+path,503,"busy",{},None)
                    read = Mock(side_effect=[error, result])
                    args = read, HOST, dict(path=path, sha256="a"*64, bytes=2)
                    if isinstance(result, Exception):
                        with self.assertRaises(type(result)):
                            read_fiscal(*args)
                    else:
                        self.assertEqual(read_fiscal(*args), result)
                    self.assertEqual([c.args for c in read.call_args_list],
                                     [(HOST, path, "a"*64, 2)]*2)
                    pause.assert_called_once_with(1)

    def test_refusals_are_terminal(self, pause):
        path = sorted(FILES)[0]
        for base, file, error in [
            (HOST, path, HTTPError(HOST+path, code, "failure", {}, None))
            for code in (403, 404, 429, 500)
        ] + [
            (HOST, path, HTTPError(HOST+"other",503,"redirect",{},None)),
            (HOST, "other", HTTPError(HOST+"other",503,"busy",{},None)),
            ("http://localhost/", path, HTTPError("http://localhost/"+path,503,"busy",{},None)),
            (HOST, path, ValueError("digest mismatch")),
        ]:
            read = Mock(side_effect=error)
            with self.assertRaises(type(error)):
                read_fiscal(read, base, dict(path=file, sha256="a"*64, bytes=2))
            read.assert_called_once()
        pause.assert_not_called()
