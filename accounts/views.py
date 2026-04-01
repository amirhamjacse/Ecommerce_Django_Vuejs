from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import (
	LoginSerializer,
	LogoutSerializer,
	MeUpdateSerializer,
	SignupSerializer,
	UserSerializer,
)


class SignupAPIView(APIView):
	permission_classes = [AllowAny]

	def post(self, request):
		serializer = SignupSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		user = serializer.save()
		return Response(
			{
				"message": "Account created successfully.",
				"user": UserSerializer(user).data,
			},
			status=status.HTTP_201_CREATED,
		)


class LoginAPIView(APIView):
	permission_classes = [AllowAny]

	def post(self, request):
		serializer = LoginSerializer(data=request.data, context={"request": request})
		serializer.is_valid(raise_exception=True)
		user = serializer.validated_data["user"]
		return Response(
			{
				"access": serializer.validated_data["access"],
				"refresh": serializer.validated_data["refresh"],
				"user": UserSerializer(user).data,
			},
			status=status.HTTP_200_OK,
		)


class LogoutAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def post(self, request):
		serializer = LogoutSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		return Response({"message": "Logged out successfully."}, status=status.HTTP_200_OK)


class MeAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def get(self, request):
		return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

	def patch(self, request):
		serializer = MeUpdateSerializer(request.user, data=request.data, partial=True)
		serializer.is_valid(raise_exception=True)
		serializer.save()
		return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)
