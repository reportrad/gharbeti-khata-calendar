import unittest
from unittest import mock

from panchanga import site
from panchanga.site import SiteProblem

HOME = """
<li><a href="/content/21/2083-panchang/" ><span> २०८३ सालको   पञ्चाङ्ग </span></a></li>
<li><a class="x" href='https://npns.gov.np/content/17/2082/'>२०८२ सालको पञ्चाङ्ग</a></li>
<li><a href="/content/9/">पञ्चाङ्ग</a></li>
"""
PDF_2083 = "https://giwmscdnone.gov.np/media/pages/files/FORMAT-2083.pdf"
PAGE = f"<script>var pdf = '{PDF_2083}';</script>"


class SiteTest(unittest.TestCase):
    def pages(self, answers):
        """The committee's site, with the page or the problem that each address answers with."""
        def fetch(address, limit, seconds=60):
            answer = answers.get(address, SiteProblem(f"{address}: 404"))
            if isinstance(answer, Exception):
                raise answer
            return answer.encode()
        return mock.patch.object(site, "fetch", fetch)

    def test_the_pdf_of_a_year_is_found_from_the_home_page(self):
        with self.pages({"https://npns.gov.np/": HOME, "https://npns.gov.np/content/21/2083-panchang/": PAGE}):
            self.assertEqual({2083: PDF_2083}, site.find_pdfs([2083, 2084]))

    def test_the_other_name_of_the_site_is_tried_when_one_is_down(self):
        with self.pages({"https://www.npns.gov.np/": HOME,
                         "https://www.npns.gov.np/content/21/2083-panchang/": PAGE}):
            self.assertEqual({2083: PDF_2083}, site.find_pdfs([2083]))

    def test_no_answer_is_a_problem_and_not_an_empty_site(self):
        with self.pages({}), self.assertRaisesRegex(SiteProblem, "www.npns.gov.np"):
            site.find_pdfs([2083])

    def test_a_page_without_a_pdf_is_a_problem(self):
        with self.pages({"https://npns.gov.np/": HOME, "https://npns.gov.np/content/21/2083-panchang/": "<p></p>"}):
            self.assertRaises(SiteProblem, site.find_pdfs, [2083])

    def test_a_pdf_somewhere_else_is_a_problem(self):
        page = PAGE.replace("giwmscdnone.gov.np", "example.com")
        with self.pages({"https://npns.gov.np/": HOME, "https://npns.gov.np/content/21/2083-panchang/": page}):
            self.assertRaises(SiteProblem, site.find_pdfs, [2083])

    def test_only_the_government_over_an_encrypted_connection(self):
        for address in ("https://npns.gov.np/", "https://giwmscdnone.gov.np/a.pdf", "https://GOV.np"):
            self.assertTrue(site.is_government(address), address)
        for address in ("http://npns.gov.np/", "https://npns.gov.np.example.com/", "https://notgov.np/", "gov.np",
                        "https://example.com/?npns.gov.np", "https://npns.gov.np@example.com/", "file:///gov.np"):
            self.assertFalse(site.is_government(address), address)
            self.assertRaises(SiteProblem, site.fetch, address, 10)

    def test_being_sent_on_to_another_site_is_refused(self):
        handler = site._StayWithGovernment()
        with self.assertRaisesRegex(SiteProblem, "outside gov.np"):
            handler.redirect_request(None, None, 302, "Found", {}, "https://example.com/panchanga.pdf")

    def test_what_is_downloaded_must_be_a_pdf(self):
        with self.pages({PDF_2083: "<html>Sorry</html>"}):
            self.assertRaises(SiteProblem, site.download, PDF_2083)
