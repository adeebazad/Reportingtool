FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
# Vite outputs to `dist` by default
RUN npm run build

FROM nginx:alpine
# Copy Vite build output from /app/dist into nginx html folder
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
