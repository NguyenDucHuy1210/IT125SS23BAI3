import logging
import time
import uuid

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from schemas import LoginRequest, ResourceCreate, ResourceResponse
from security import (
    create_access_token,
    get_current_user,
    require_admin,
    users,
)

app = FastAPI(
    title="Learning Resource Management API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("resource_api")


resources = [
    {
        "id": 1,
        "title": "JWT Authorization",
        "description": "Tài liệu hướng dẫn giải mã JWT",
        "url": "https://example.com/jwt.pdf",
        "is_published": True,
        "created_by": "admin01",
    },
    {
        "id": 2,
        "title": "FastAPI Security",
        "description": "Tài liệu bảo mật FastAPI",
        "url": "https://example.com/security.pdf",
        "is_published": False,
        "created_by": "admin01",
    },
]


@app.middleware("http")
async def request_middleware(request, call_next):
    request_id = str(uuid.uuid4())
    start_time = time.perf_counter()

    response = await call_next(request)

    process_time = time.perf_counter() - start_time

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = f"{process_time:.6f}"

    logger.info(
        "request_id=%s method=%s path=%s status=%s process_time=%.6f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        process_time,
    )

    return response


@app.post("/auth/login")
def login(data: LoginRequest):
    user = users.get(data.username)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if user["password"] != data.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is locked",
        )

    token = create_access_token(
        username=user["username"],
        role=user["role"],
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }


@app.get("/users/me")
def get_me(
    current_user: dict = Depends(get_current_user),
):
    return {
        "username": current_user["username"],
        "role": current_user["role"],
        "is_active": current_user["is_active"],
    }


@app.get("/resources")
def get_resources(
    current_user: dict = Depends(get_current_user),
):
    if current_user["role"] == "admin":
        return resources

    return [
        resource
        for resource in resources
        if resource["is_published"] is True
    ]


@app.get(
    "/resources/{resource_id}",
    response_model=ResourceResponse,
)
def get_resource(
    resource_id: int,
    current_user: dict = Depends(get_current_user),
):
    resource = next(
        (
            item
            for item in resources
            if item["id"] == resource_id
        ),
        None,
    )

    if resource is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found",
        )

    if (
        current_user["role"] != "admin"
        and resource["is_published"] is False
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found",
        )

    return resource


@app.post("/resources")
def create_resource(
    data: ResourceCreate,
    current_user: dict = Depends(require_admin),
):
    new_id = max(
        [resource["id"] for resource in resources],
        default=0,
    ) + 1

    resource = {
        "id": new_id,
        "title": data.title,
        "description": data.description,
        "url": str(data.url),
        "is_published": False,
        "created_by": current_user["username"],
    }

    resources.append(resource)

    return resource


@app.patch("/resources/{resource_id}/publish")
def publish_resource(
    resource_id: int,
    current_user: dict = Depends(require_admin),
):
    resource = next(
        (
            item
            for item in resources
            if item["id"] == resource_id
        ),
        None,
    )

    if resource is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found",
        )

    resource["is_published"] = True

    return {
        "message": "Resource published successfully",
        "resource": resource,
    }


@app.delete("/resources/{resource_id}")
def delete_resource(
    resource_id: int,
    current_user: dict = Depends(require_admin),
):
    resource = next(
        (
            item
            for item in resources
            if item["id"] == resource_id
        ),
        None,
    )

    if resource is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found",
        )

    resources.remove(resource)

    return {
        "message": "Resource deleted successfully",
        "deleted_by": current_user["username"],
        "resource_id": resource_id,
    }


@app.get("/health")
def health():
    return {
        "status": "UP",
    }