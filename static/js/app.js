// App specific logic
document.addEventListener('DOMContentLoaded', () => {
    // Populate dataset dropdowns if they exist
    const dsSelects = document.querySelectorAll('.dataset-select');
    if(dsSelects.length > 0) {
        fetch('/api/datasets')
            .then(res => res.json())
            .then(data => {
                dsSelects.forEach(select => {
                    select.innerHTML = '<option value="">Select a Dataset...</option>';
                    data.forEach(d => {
                        const opt = document.createElement('option');
                        opt.value = d.id;
                        opt.textContent = `${d.filename} (${d.row_count} rows) - ${d.upload_date.split('T')[0]}`;
                        select.appendChild(opt);
                    });
                });
            });
    }
});
