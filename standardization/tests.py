from django.test import TestCase
from django.urls import reverse

from datasets.models import DatasetImport, ImportedRecord

from .models import StandardizationResult


class StandardizationNavigationTests(TestCase):
    def test_result_link_opens_its_details_page(self):
        dataset_import = DatasetImport.objects.create(
            source_department=DatasetImport.DEPARTMENT_TAX,
            original_filename='tax-records.csv',
            file_format='CSV',
            source_file='',
        )
        source_record = ImportedRecord.objects.create(
            dataset_import=dataset_import,
            row_number=1,
            source_department=DatasetImport.DEPARTMENT_TAX,
            accepted=True,
            original_data={'property_no': 'T-1'},
        )
        result = StandardizationResult.objects.create(
            source_record=source_record,
            standardized_data={'property_id': 'T-1'},
            is_valid=True,
        )

        home_response = self.client.get(reverse('standardization_home'))

        self.assertEqual(home_response.status_code, 200)
        self.assertContains(
            home_response,
            f'href="{reverse("standardization_detail", args=[result.id])}"',
            html=False,
        )

        detail_response = self.client.get(
            reverse('standardization_detail', args=[result.id]),
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, 'tax-records.csv')
