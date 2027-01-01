"""Tests for the output formats added alongside the originals, and for parsing text."""

import traceback
from dataclasses import replace
from ipaddress import ip_address

import pytest

from proxyproviders import Proxy, ProxyFormat


@pytest.fixture
def proxy():
    return Proxy(
        id="p1",
        username="user",
        password="pass",
        proxy_address="proxy.example.com",
        port=8080,
        protocols=["http", "https"],
    )


@pytest.fixture
def socks_proxy(proxy):
    proxy.port = 1080
    proxy.protocols = ["socks5"]
    return proxy


URL = "http://user:pass@proxy.example.com:8080"
SOCKS_URL = "socks5://user:pass@proxy.example.com:1080"


class TestNewFormats:
    def test_every_format_has_a_formatter(self, proxy):
        for format_type in ProxyFormat:
            assert proxy.format(format_type)
            assert proxy.format(format_type.value) == proxy.format(format_type)

    def test_httpx_is_the_url_for_the_proxy_argument(self, proxy):
        assert proxy.format(ProxyFormat.HTTPX) == URL

    def test_scrapy(self, proxy):
        assert proxy.format(ProxyFormat.SCRAPY) == URL

    def test_urllib_matches_requests(self, proxy):
        assert proxy.format(ProxyFormat.URLLIB) == {"http": URL, "https": URL}
        assert proxy.format(ProxyFormat.URLLIB) == proxy.format(ProxyFormat.REQUESTS)

    def test_env(self, proxy):
        assert proxy.format(ProxyFormat.ENV) == {
            "HTTP_PROXY": URL,
            "http_proxy": URL,
            "HTTPS_PROXY": URL,
            "https_proxy": URL,
        }

    def test_env_for_socks_adds_all_proxy(self, socks_proxy):
        env = socks_proxy.format(ProxyFormat.ENV)
        assert env["ALL_PROXY"] == env["all_proxy"] == SOCKS_URL
        assert env["HTTPS_PROXY"] == SOCKS_URL

    def test_host_port_user_pass(self, proxy):
        assert proxy.format(ProxyFormat.HOST_PORT_USER_PASS) == (
            "proxy.example.com:8080:user:pass"
        )

    def test_host_port_without_credentials(self, proxy):
        proxy.username = proxy.password = ""
        assert proxy.format(ProxyFormat.HOST_PORT_USER_PASS) == "proxy.example.com:8080"


class TestNoCredentials:
    """A proxy that needs no login must not get an empty ':@' in its URL."""

    def test_to_url(self, proxy):
        proxy.username = proxy.password = ""
        assert proxy.to_url() == "http://proxy.example.com:8080"
        assert proxy.format(ProxyFormat.REQUESTS)["https"] == (
            "http://proxy.example.com:8080"
        )

    def test_playwright_omits_credentials(self, proxy):
        proxy.username = proxy.password = ""
        assert proxy.format(ProxyFormat.PLAYWRIGHT) == {
            "server": "http://proxy.example.com:8080"
        }


class TestFromString:
    @pytest.mark.parametrize(
        "text",
        [
            "http://user:pass@proxy.example.com:8080",
            "user:pass@proxy.example.com:8080",
            "proxy.example.com:8080:user:pass",
            "  proxy.example.com:8080:user:pass\n",
        ],
    )
    def test_accepted_forms(self, text):
        proxy = Proxy.from_string(text)
        assert proxy.to_url() == URL
        assert proxy.id == "proxy.example.com:8080"
        assert proxy.protocols == ["http", "https"]

    def test_host_and_port_only(self):
        proxy = Proxy.from_string("203.0.113.7:3128")
        assert (proxy.username, proxy.password) == ("", "")
        assert proxy.to_url() == "http://203.0.113.7:3128"

    def test_socks_url(self):
        proxy = Proxy.from_url(SOCKS_URL)
        assert proxy.protocols == ["socks5"]
        assert proxy.to_url() == SOCKS_URL

    def test_password_may_contain_colons(self):
        proxy = Proxy.from_string("proxy.example.com:8080:user:pa:ss:word")
        assert proxy.password == "pa:ss:word"

    @pytest.mark.parametrize("password", ["p#ss", "pa/ss", "p?ss", "p@ss", "p%41ss"])
    def test_round_trips_through_to_url(self, password):
        original = Proxy(
            id="x",
            username="user-country-us",
            password=password,
            proxy_address="proxy.example.com",
            port=8080,
        )
        parsed = Proxy.from_url(original.to_url())
        assert (parsed.username, parsed.password) == ("user-country-us", password)
        assert parsed.to_url() == original.to_url()

    def test_round_trips_through_host_port_user_pass(self, proxy):
        line = proxy.format(ProxyFormat.HOST_PORT_USER_PASS)
        assert Proxy.from_string(line).to_url() == proxy.to_url()

    def test_id_and_extra_fields(self):
        proxy = Proxy.from_string(URL, id="mine", country_code="US")
        assert proxy.id == "mine"
        assert proxy.country_code == "US"

    @pytest.mark.parametrize(
        "text",
        [
            "",
            "   ",
            "proxy.example.com",
            "proxy.example.com:notaport",
            "proxy.example.com:99999",
            "proxy.example.com:8080:useronly",
            "http://proxy.example.com",
            "http://user:pass@proxy.example.com:notaport",
            "ftp://proxy.example.com:21",
            "https://user:pass@proxy.example.com:8080",
            ":8080",
        ],
    )
    def test_rejects_what_it_cannot_parse(self, text):
        with pytest.raises(ValueError):
            Proxy.from_string(text)

    def test_error_does_not_guess_at_https(self):
        with pytest.raises(ValueError, match="TLS to the proxy"):
            Proxy.from_url("https://proxy.example.com:8080")


class TestParsingEdgeCases:
    """Cases the first version of the parser got wrong."""

    def test_at_sign_in_a_colon_form_password(self):
        proxy = Proxy.from_string("1.2.3.4:8080:user:p@ss")
        assert (proxy.proxy_address, proxy.port) == ("1.2.3.4", 8080)
        assert (proxy.username, proxy.password) == ("user", "p@ss")

    def test_colon_form_is_never_reinterpreted_as_another_host(self):
        """An '@host:port' inside the password must not become the proxy address."""
        proxy = Proxy.from_string("1.2.3.4:8080:user:x@evil.example:9000")
        assert (proxy.proxy_address, proxy.port) == ("1.2.3.4", 8080)
        assert proxy.password == "x@evil.example:9000"

    @pytest.mark.parametrize("password", ["p@ss", "a:b@c", "p#ss/w?rd", "pä55"])
    def test_host_port_user_pass_round_trips(self, proxy, password):
        proxy.password = password
        line = proxy.format(ProxyFormat.HOST_PORT_USER_PASS)
        parsed = Proxy.from_string(line)
        assert parsed.password == password
        assert parsed.to_url() == proxy.to_url()

    def test_user_pass_at_host_port_still_parses(self):
        proxy = Proxy.from_string("user:pass@proxy.example.com:8080")
        assert proxy.to_url() == URL

    @pytest.mark.parametrize(
        "text",
        [
            "http://proxy.example.com:0",
            "proxy.example.com:0",
            "h :8080",
            "http://proxy.example.com:8080/path",
            "http://proxy.example.com:8080?x=1",
        ],
    )
    def test_rejects_malformed_addresses(self, text):
        with pytest.raises(ValueError):
            Proxy.from_string(text)

    def test_trailing_slash_is_allowed(self):
        assert Proxy.from_url("http://proxy.example.com:8080/").port == 8080


class TestIPv6:
    def test_url_round_trip(self):
        proxy = Proxy.from_url("http://user:pass@[2001:db8::1]:8080")
        assert proxy.proxy_address == "2001:db8::1"
        assert proxy.to_url() == "http://user:pass@[2001:db8::1]:8080"
        assert Proxy.from_url(proxy.to_url()).proxy_address == "2001:db8::1"

    def test_host_port_user_pass_round_trip(self):
        proxy = Proxy.from_string("[2001:db8::1]:8080:user:pass")
        assert (proxy.proxy_address, proxy.port) == ("2001:db8::1", 8080)
        line = proxy.format(ProxyFormat.HOST_PORT_USER_PASS)
        assert line == "[2001:db8::1]:8080:user:pass"
        assert Proxy.from_string(line).to_url() == proxy.to_url()

    def test_playwright_server(self):
        proxy = Proxy.from_string("[::1]:8080")
        assert proxy.format(ProxyFormat.PLAYWRIGHT) == {"server": "http://[::1]:8080"}

    def test_unbracketed_ipv6_is_rejected(self):
        with pytest.raises(ValueError):
            Proxy.from_string("2001:db8::1:8080")

    @pytest.mark.parametrize(
        "text",
        [
            "2001:470:1f0b:9::2:8080",
            "2001:470:1f0b:9::2",
            "2001:470:1f0b:9::2:8080:user:pass",
            "2001:470:1f0b:9::2:8080:user:pa:ss@word",
            "2001:470:1:2:3:4:5:6:8080",
            "fe80:1::2%eth0:8080",
        ],
    )
    def test_unbracketed_ipv6_is_not_read_as_host_and_port(self, text):
        with pytest.raises(ValueError, match="square brackets"):
            Proxy.from_string(text)

    @pytest.mark.parametrize("host", ["cafe", "db", "a1"])
    @pytest.mark.parametrize(
        "username, password",
        [("user", "pa::ss"), ("me@mail.com", "1::2"), ("abc", "1::2"), ("", "1234")],
    )
    def test_short_host_name_still_parses(self, host, username, password):
        proxy = Proxy.from_string(f"{host}:8080:{username}:{password}")
        assert (proxy.proxy_address, proxy.port) == (host, 8080)
        assert (proxy.username, proxy.password) == (username, password)


class TestErrorsNeverRepeatTheText:
    @pytest.mark.parametrize(
        "text",
        [
            "s3cret",
            "host;80;user;s3cret",
            "user:s3cret",
            "user:s3cret:host:80",
            "host:80:s3cret",
            "ho st:80:user:s3cret",
            "host:0:user:s3cret",
            "host:\u00b2:user:s3cret",
            "http://user:s3cret@host",
            "http://user:s3cret@host:0",
            "http://user:s3cret@host:abc",
            "http://host:80:user:s3cret",
            "http://user:s3cret@host:99999",
            "http://user:s3cret@host:80/path",
            "http://user:s3cret@ho st:80",
            "http://user:pa/s3cret@host:80",
            "http://user:s3cret@host:8\t0",
            "http://user:s3cret\u2100@host:80",
            "http://user:[s3cret]@[host:80",
            "https://user:s3cret@host:80",
            "ftp://user:s3cret@host:80",
            "s3cret:pa://ss@host:80",
            "2001:470::2:8080:user:s3cret",
        ],
    )
    def test_message(self, text):
        with pytest.raises(ValueError) as caught:
            Proxy.from_string(text)
        assert "s3cret" not in "".join(traceback.format_exception(caught.value))
        assert caught.value.__context__ is None

    @pytest.mark.parametrize("separator", ["/", "?", "#"])
    @pytest.mark.parametrize("scheme", ["", "http://"])
    def test_reserved_character_in_a_login_is_named(self, scheme, separator):
        with pytest.raises(ValueError, match="Percent-encode") as caught:
            Proxy.from_string(f"{scheme}user:s3{separator}cret@203.0.113.7:8080")
        assert "s3" not in str(caught.value)

    @pytest.mark.parametrize(
        "text", ["user:12345678:host:80", "http://user:pass@host:12345678"]
    )
    def test_port_is_not_repeated(self, text):
        with pytest.raises(ValueError, match="must be from 1 to 65535") as caught:
            Proxy.from_string(text)
        assert "12345678" not in str(caught.value)


class TestTextThatParsedToTheWrongProxy:
    @pytest.mark.parametrize(
        "text, username, password",
        [
            ("token@203.0.113.7:8080", "token", ""),
            ("me@mail.com:123:abc@203.0.113.7:8080", "me@mail.com", "123:abc"),
            ("user:123:abc@203.0.113.7:8080", "user", "123:abc"),
            ("user:123:abc@203.0.113.7:8080/", "user", "123:abc"),
            ("user.name:123:abc@203.0.113.7:8080", "user.name", "123:abc"),
            ("user:123:a@b@203.0.113.7:8080", "user", "123:a@b"),
            ("user:123:a/b#c@203.0.113.7:8080", "user", "123:a/b#c"),
            ("user:123:a%2Fb@203.0.113.7:8080", "user", "123:a/b"),
            ("me%40mail.com:123:abc@203.0.113.7:8080", "me@mail.com", "123:abc"),
        ],
    )
    def test_login_before_the_host(self, text, username, password):
        proxy = Proxy.from_string(text)
        assert (proxy.proxy_address, proxy.port) == ("203.0.113.7", 8080)
        assert (proxy.username, proxy.password) == (username, password)

    @pytest.mark.parametrize("username", ["", "abc", "user"])
    def test_login_with_colons_before_the_host_is_unchanged(self, username):
        proxy = Proxy.from_string(f"{username}:::x@203.0.113.7:8080")
        assert (proxy.proxy_address, proxy.port) == ("203.0.113.7", 8080)
        assert (proxy.username, proxy.password) == (username, "::x")

    @pytest.mark.parametrize(
        "login, username, password",
        [("token", "token", ""), ("user:123:abc", "user", "123:abc")],
    )
    def test_login_before_a_bracketed_ipv6_host(self, login, username, password):
        proxy = Proxy.from_string(f"{login}@[2001:470:1f0b::2]:8080")
        assert (proxy.proxy_address, proxy.port) == ("2001:470:1f0b::2", 8080)
        assert (proxy.username, proxy.password) == (username, password)

    @pytest.mark.parametrize(
        "username, password",
        [
            ("me@mail.com", "pass"),
            ("me@mail.com", "1234"),
            ("me@mail.com", "1::2"),
            ("me@mail.com", "99999"),
            ("me@mail.com", "pass@203.0.113.9:9000"),
            ("user", "x@203.0.113.9:9000"),
            ("", "pass"),
        ],
    )
    @pytest.mark.parametrize(
        "host",
        ["proxy.example.com", "203.0.113.7", "[2001:470::2]", "localhost", "gateway"],
    )
    def test_colon_form_with_at_signs_is_unchanged(self, host, username, password):
        proxy = Proxy.from_string(f"{host}:8080:{username}:{password}")
        assert (proxy.proxy_address, proxy.port) == (host.strip("[]"), 8080)
        assert (proxy.username, proxy.password) == (username, password)

    @pytest.mark.parametrize(
        "text",
        [
            "203.0.113.7:8080:me@203.0.113.9:9000",
            "[203.0.113.7]:8080:me@203.0.113.9:9000",
            "gw:8080:me@203.0.113.9:99999",
        ],
    )
    def test_colon_form_wins_when_the_end_is_not_a_better_proxy(self, text):
        host, port, username, password = text.split(":")
        proxy = Proxy.from_string(text)
        assert (proxy.proxy_address, proxy.port) == (host.strip("[]"), int(port))
        assert (proxy.username, proxy.password) == (username, password)

    def test_line_break_outside_the_port_is_still_dropped(self):
        proxy = Proxy.from_string("http://user:pa\nss@203.0.113.7:8080")
        assert proxy.to_url() == "http://user:pass@203.0.113.7:8080"

    @pytest.mark.parametrize(
        "text",
        [
            "http//203.0.113.7:8080",
            "http//203.0.113.7:8080:user:pass",
            "http//user:123:abc@203.0.113.7:8080",
            "DOMAIN\\user:123:abc@gw.example.com:8080",
            "http://203.0.113.7:80\t25",
            "http://203.0.113.7:80\t25/",
            "user:pass@203.0.113.7:80\n25",
        ],
    )
    def test_typos_are_refused(self, text):
        with pytest.raises(ValueError):
            Proxy.from_string(text)

    @pytest.mark.parametrize("character", "/\\?#@[] ")
    def test_character_no_host_can_have_is_refused(self, character):
        with pytest.raises(ValueError):
            Proxy.from_string(f"gw{character}example.com:8080:user:pass")


class TestValuesThatAreNotText:
    @pytest.mark.parametrize(
        "username, password, url, line, playwright",
        [
            ("user", 48151623, "user:48151623@", ":user:48151623", "48151623"),
            (1001, 0, "1001:0@", ":1001:0", "0"),
            ("key", None, "key:@", ":key:", ""),
            ("user", b"p@ss", "user:p%40ss@", None, b"p@ss"),
            ("key", b"", "key:@", None, ""),
        ],
    )
    def test_login(self, proxy, username, password, url, line, playwright):
        proxy.username, proxy.password = username, password

        assert proxy.to_url() == f"http://{url}proxy.example.com:8080"
        assert proxy.format("requests")["https"] == proxy.to_url()
        assert proxy.format("playwright")["username"] == str(username)
        assert proxy.format("playwright")["password"] == playwright
        if line:
            assert proxy.format("host_port_user_pass") == (
                f"proxy.example.com:8080{line}"
            )

    @pytest.mark.parametrize(
        "address, host",
        [("203.0.113.7", "203.0.113.7"), ("2001:db8::1", "[2001:db8::1]")],
    )
    def test_ipaddress_object_as_host(self, proxy, address, host):
        proxy.proxy_address = ip_address(address)

        assert proxy.to_url() == f"http://user:pass@{host}:8080"
        assert proxy.format("playwright")["server"] == f"http://{host}:8080"
        assert proxy.format("host_port_user_pass") == f"{host}:8080:user:pass"

    @pytest.mark.parametrize("output", list(ProxyFormat))
    def test_same_output_as_for_text(self, proxy, output):
        text = replace(
            proxy, username="1001", password="4815", proxy_address="203.0.113.7"
        )
        other = replace(
            proxy,
            username=1001,
            password=4815,
            proxy_address=ip_address("203.0.113.7"),
        )

        assert other.format(output) == text.format(output)

    def test_missing_host_is_still_an_error(self, proxy):
        proxy.proxy_address = None

        with pytest.raises(TypeError):
            proxy.to_url()


class OwnUrl(Proxy):
    def to_url(self, protocol="http"):
        return f"{protocol}://{self.proxy_address}:{self.port}"


class RequiredProtocol(Proxy):
    def to_url(self, protocol):
        return f"{protocol}://{self.proxy_address}:{self.port}"


class RemoteDns(Proxy):
    def to_url(self, protocol="socks5h"):
        return super().to_url(protocol or "socks5h")


class OtherDefault(Proxy):
    def to_url(self, protocol="https"):
        return super().to_url(protocol)


class NoneMeansSocks(Proxy):
    def to_url(self, protocol=None):
        return super().to_url(protocol or "socks5")


@pytest.mark.parametrize(
    "proxy_class, url",
    [
        (OwnUrl, "http://h:80"),
        (RequiredProtocol, "http://h:80"),
        (RemoteDns, "socks5h://h:80"),
        (OtherDefault, "http://h:80"),
        (NoneMeansSocks, "socks5://h:80"),
    ],
)
def test_url_format_of_a_subclass_with_its_own_to_url(proxy_class, url):
    proxy = proxy_class(id="1", username="", password="", proxy_address="h", port=80)

    assert proxy.format() == proxy.format("url") == url
    assert proxy.format("url", protocol="https") == "https://h:80"


@pytest.mark.parametrize("field", ["username", "password"])
@pytest.mark.parametrize("character", ["\n", "\r", "\t", "\x00", "\x1f"])
def test_curl_refuses_a_login_that_it_would_ignore(proxy, field, character):
    unusable = replace(proxy, **{field: f"s3cret{character}"})

    with pytest.raises(ValueError, match="username or password of the proxy") as caught:
        unusable.format(ProxyFormat.CURL)

    assert "s3cret" not in str(caught.value)
    assert unusable.format(ProxyFormat.ENV)["HTTP_PROXY"] == unusable.to_url()


def test_curl_keeps_other_unusual_logins(proxy):
    unusual = replace(proxy, username="a b%0A", password="\x7f é:@/")

    assert unusual.format(ProxyFormat.CURL) == ["-x", unusual.to_url()]
