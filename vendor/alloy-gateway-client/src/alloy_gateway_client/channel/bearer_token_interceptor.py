import grpc


class BearerTokenInterceptor(grpc.aio.UnaryUnaryClientInterceptor):
    def __init__(self, token: str):
        self.token = token

    async def intercept_unary_unary(
        self,
        continuation,
        client_call_details,
        request,
    ):
        metadata = list(client_call_details.metadata or ())
        metadata.append(("authorization", f"Bearer {self.token}"))

        new_details = client_call_details._replace(
            metadata=metadata,
        )

        return await continuation(new_details, request)
