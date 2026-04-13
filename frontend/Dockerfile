FROM node:20-alpine

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json ./
RUN npm install

# Copy source
COPY . .

# Expose port
EXPOSE 3000

# Chạy ở chế độ Development và cho phép kết nối từ bên ngoài
CMD ["npm", "run", "dev", "--", "-H", "0.0.0.0"]
