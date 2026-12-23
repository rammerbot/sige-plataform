"""
Pruebas de aislamiento multiempresa (RB-001 / CA-01).
Verifican que un usuario de un tenant no puede ver ni operar datos de otro.
"""
import pytest
from django.urls import reverse
from rest_framework import status


@pytest.mark.django_db
class TestAuthentication:
    def test_login_success(self, api_client, user_a):
        response = api_client.post(
            "/api/v1/auth/login/",
            {"email": "admin@alpha.com", "password": "TestPass123!"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data
        assert "refresh" in response.data
        assert response.data["user"]["email"] == "admin@alpha.com"
        assert len(response.data["memberships"]) >= 1

    def test_login_invalid(self, api_client, user_a):
        response = api_client.post(
            "/api/v1/auth/login/",
            {"email": "admin@alpha.com", "password": "wrong"},
            format="json",
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_requires_auth(self, api_client):
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_me_authenticated(self, api_client, user_a):
        api_client.force_authenticate(user=user_a)
        response = api_client.get("/api/v1/auth/me/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["user"]["email"] == "admin@alpha.com"
        assert len(response.data["memberships"]) >= 1


@pytest.mark.django_db
class TestTenantIsolation:
    def test_user_sees_only_own_tenants(self, api_client, user_a, tenant_a, tenant_b):
        api_client.force_authenticate(user=user_a)
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(t["id"]) for t in results]
        assert str(tenant_a.id) in ids
        assert str(tenant_b.id) not in ids

    def test_user_b_cannot_see_tenant_a(self, api_client, user_b, tenant_a, tenant_b):
        api_client.force_authenticate(user=user_b)
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(t["id"]) for t in results]
        assert str(tenant_b.id) in ids
        assert str(tenant_a.id) not in ids

    def test_platform_admin_sees_all(self, api_client, platform_admin, tenant_a, tenant_b):
        api_client.force_authenticate(user=platform_admin)
        response = api_client.get("/api/v1/tenants/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(t["id"]) for t in results]
        assert str(tenant_a.id) in ids
        assert str(tenant_b.id) in ids


@pytest.mark.django_db
class TestCompanyIsolation:
    def test_user_sees_only_own_companies(
        self, api_client, user_a, company_a, company_b, tenant_a
    ):
        api_client.force_authenticate(user=user_a)
        api_client.credentials(HTTP_X_TENANT_ID=str(tenant_a.id))
        response = api_client.get("/api/v1/companies/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(c["id"]) for c in results]
        assert str(company_a.id) in ids
        assert str(company_b.id) not in ids

    def test_user_b_cannot_access_company_a_detail(
        self, api_client, user_b, company_a, tenant_b
    ):
        api_client.force_authenticate(user=user_b)
        api_client.credentials(HTTP_X_TENANT_ID=str(tenant_b.id))
        response = api_client.get(f"/api/v1/companies/{company_a.id}/")
        # 404 porque el queryset filtra por membresía
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestBranchIsolation:
    def test_user_sees_only_own_branches(
        self, api_client, user_a, branch_a, branch_b, company_a, tenant_a
    ):
        api_client.force_authenticate(user=user_a)
        api_client.credentials(
            HTTP_X_TENANT_ID=str(tenant_a.id),
            HTTP_X_COMPANY_ID=str(company_a.id),
        )
        response = api_client.get("/api/v1/branches/")
        assert response.status_code == status.HTTP_200_OK
        results = response.data.get("results", response.data)
        ids = [str(b["id"]) for b in results]
        assert str(branch_a.id) in ids
        assert str(branch_b.id) not in ids


@pytest.mark.django_db
class TestMembershipModel:
    def test_user_memberships(self, user_a, tenant_a, company_a):
        memberships = user_a.get_memberships()
        assert memberships.count() == 1
        m = memberships.first()
        assert m.tenant_id == tenant_a.id
        assert m.company_id == company_a.id
        assert m.is_owner is True

    def test_soft_delete_tenant(self, tenant_a):
        tenant_a.soft_delete()
        assert tenant_a.is_active is False
        assert tenant_a.deleted_at is not None
        tenant_a.restore()
        assert tenant_a.is_active is True
        assert tenant_a.deleted_at is None
