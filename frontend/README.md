# File Converter Frontend

A modern, responsive web interface for the Serverless File Converter API.

## Features

- 🎨 **Modern UI**: Beautiful gradient design with smooth animations
- 📤 **File Upload**: Drag-and-drop or click to upload files
- 🔄 **Real-time Status**: Automatic polling of job status updates
- 📥 **Download Results**: Direct download links for completed conversions
- 💾 **Local Storage**: Jobs are saved locally and persist across sessions
- 📱 **Responsive**: Works on desktop, tablet, and mobile devices

## Setup

1. **Deploy your backend API** using AWS SAM (if not already deployed)
   ```bash
   sam deploy --guided
   ```

2. **Get your API Gateway URL** from the deployment output (look for `ApiUrl`)

3. **Open the frontend**:
   - Simply open `index.html` in a web browser, or
   - Serve it using a local web server:
     ```bash
     # Python 3
     python -m http.server 8000
     
     # Node.js
     npx http-server
     ```

4. **Configure the API URL**:
   - Enter your API Gateway URL in the configuration section
   - Click "Save" to store the configuration

## Usage

### Uploading and Converting Files

1. **Upload a file**:
   - Drag and drop a file onto the upload area, or
   - Click the upload area to browse and select a file
   - Supported formats: PDF, DOCX, TXT, JPG, PNG

2. **Select target format**:
   - After selecting a file, the dropdown will show available conversion formats
   - Choose your desired output format

3. **Submit conversion**:
   - Click "Upload & Convert" button
   - The file will be uploaded to S3 and a conversion job will be created

4. **Monitor progress**:
   - Jobs appear in the "Conversion Jobs" section
   - Status updates automatically (polls every 5 seconds)
   - When completed, a "Download" button will appear

5. **Download results**:
   - Click the "Download" button to get your converted file
   - The download link is valid for 1 hour

## API Endpoints Used

The frontend interacts with the following API endpoints:

- `GET /formats` - Get supported conversion formats
- `POST /upload` - Get presigned URL for file upload
- `POST /convert` - Submit a conversion job
- `GET /jobs/{job_id}` - Get job status and download URL

## Browser Compatibility

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)
- Mobile browsers (iOS Safari, Chrome Mobile)

## Features in Detail

### File Upload Flow

1. User selects/drops a file
2. Frontend requests presigned URL from `/upload` endpoint
3. File is uploaded directly to S3 using the presigned URL
4. Frontend submits conversion job via `/convert` endpoint
5. Job is tracked and status is polled automatically

### Job Status Polling

- Active jobs (PENDING, PROCESSING) are polled every 5 seconds
- Completed/FAILED jobs stop being polled
- Job data is stored in browser localStorage

### Error Handling

- Network errors are displayed as toast notifications
- Invalid file types are rejected with clear error messages
- API errors are shown with descriptive messages

## Customization

### Changing Colors

Edit the CSS variables in `styles.css`:

```css
:root {
    --primary-color: #6366f1;
    --success-color: #10b981;
    --error-color: #ef4444;
    /* ... */
}
```

### Adjusting Poll Interval

In `script.js`, change the polling interval:

```javascript
setInterval(pollJobStatuses, 5000); // Change 5000 to desired milliseconds
```

## Troubleshooting

### API URL not working

- Ensure your API Gateway is deployed and accessible
- Check CORS settings on your API (the backend includes CORS headers)
- Verify the URL doesn't have a trailing slash

### Files not uploading

- Check browser console for errors
- Verify S3 bucket permissions
- Ensure presigned URL generation is working

### Jobs not updating

- Check that the API endpoint `/jobs/{job_id}` is accessible
- Verify DynamoDB table permissions
- Check browser console for API errors

## Security Notes

- API URL is stored in browser localStorage (not secure for production)
- For production, consider:
  - Using environment variables
  - Implementing authentication
  - Using a backend proxy instead of direct API calls
  - Storing API URL server-side

## License

This frontend is provided as-is for use with the Serverless File Converter API.

