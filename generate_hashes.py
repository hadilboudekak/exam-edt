from backend.auth import hash_password

print("admin:", hash_password("Admin@123"))
print("chef :", hash_password("Chef@123"))
print("vice :", hash_password("Vice@123"))
